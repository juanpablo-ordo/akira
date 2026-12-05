"""Pendientes activadas: mantener SL/TP de estructura y proteger después de avanzar."""
import math
from execution import BUY,Blocked
from strategy import round_price
from runner import runner_exit


class PositionManager:
    def __init__(self,g,planner):self.g,self.planner=g,planner;self.last_stats_save=0.0

    def restore_previous_protection(self,p,row):
        """Only existing legacy positions; never creates or adds market exposure."""
        if float(p.sl)>0:return False
        original=float(row.get('initial_sl',0) or (row.get('plan') or {}).get('sl',0) or 0)
        side=1 if int(p.type)==BUY else -1
        if original<=0:
            raise Blocked('Posición anterior sin SL ni invalidación registrada: añade protección en MT5; no inventar un corte monetario')
        return self.g.update_stop(p,original,reason='restaurar protección de posición anterior',allow_restore=True)

    def restore_wider_stop(self, position, row, initial, price, side, now):
        g = self.g
        live = float(position.sl)
        previous = row.get('stop_discrepancy') or {}
        same = (previous.get('observed_sl'), previous.get('initial_sl')) == (live, initial)
        # Retry promptly when price crosses back to the executable side.
        reachable = side*(price-initial) > 0
        if same and previous.get('reachable') == reachable and now-previous['checked_at'] < 5:
            return
        evidence = {'initial_sl': initial, 'observed_sl': live, 'checked_at': now,
                    'reachable': reachable, 'price': price, 'state': 'OBSERVADO'}
        row['stop_discrepancy'] = evidence
        if not reachable:
            evidence['state'] = 'NIVEL ORIGINAL FUERA DEL PRECIO EJECUTABLE'
        else:
            try:
                sent = g.update_stop(position, initial, reason='restablecer el SL original registrado tras detectar mayor exposición')
                evidence['state'] = 'SOLICITUD ENVIADA' if sent else 'SIN ENVÍO'
            except Blocked as exc:
                evidence['state'] = 'RECHAZADO'
                evidence['reason'] = str(exc)[:250]
        if not same or evidence['state'] != previous['state']:
            g.log.report(position.symbol, 'PROTECCIÓN', f'Ticket {position.ticket}: SL registrado {initial:g}, observado {live:g}. {evidence["state"]}')
            g.journal.save()

    def step(self,snap):
        g=self.g;now=g.clock()
        # SENTINEL/SNAPMAP OCO: si una pendiente propia se activa, retirar la
        # pendiente opuesta del mismo símbolo. Nunca toca órdenes manuales/otros EAs.
        if bool(g.cfg.get('pending',{}).get('oco_cancel_opposite_on_fill',True)):
            for p in snap.positions:
                if not g.owned(p):continue
                pside=1 if int(p.type)==BUY else -1
                for o in list(snap.orders):
                    if o.symbol!=p.symbol or not g.owned_order(o):continue
                    oside=1 if int(o.type)%2==0 else -1
                    if oside==pside:continue
                    try:g.cancel(o,'OCO SNAPMAP · la tesis opuesta se retira al activarse una posición propia')
                    except Blocked as exc:g.log.report(o.symbol,'OCO',str(exc))

        for p in snap.positions:
            if not g.owned(p) or p.symbol in g.journal.data['intents']:continue
            row=g.journal.data['positions'].get(str(p.ticket)) or {}
            try:
                if not g.owned_order(p):
                    self.restore_previous_protection(p,row)
                    continue
                plan=row.get('plan') or {};side=1 if int(p.type)==BUY else -1
                initial=float(row.get('initial_sl',0) or plan.get('sl',0) or 0)
                if initial<=0:
                    g.log.report(p.symbol,'PROTECCIÓN','Pendiente activada sin invalidación original: conservar niveles MT5 y revisar diario');continue
                if float(p.sl)<=0:
                    g.update_stop(p,initial,tp=float(p.tp) or float(plan.get('tp',0)),allow_restore=True);continue
                cache=self.planner.caches.get(p.symbol);frames=cache.frames if cache else {}
                structural_runner=(plan.get('lane')=='RUNNER' or (plan.get('lane')=='PENDING' and
                    (str(plan.get('key','')).startswith('RUN:M30:') or g.cfg['management'].get('pending_fills_as_runners',False)))) and g.cfg['management'].get('runner_structure_only',True)
                if structural_runner:row['management_style']='RUNNER_ESTRUCTURAL'
                from runner_policy import RunnerExitPolicy,RunnerPerformanceTracker
                exit_tf=RunnerExitPolicy.timeframe(plan,g.cfg)
                f=frames.get(exit_tf) if structural_runner else frames.get('M15') or frames.get('M5')
                if structural_runner and not f:
                    row['protection_state']=f'Runner conserva SL: esperando estructura {exit_tf} confirmada'
                # Fresh broker quotes suffice for the configured breakeven floor.
                # Missing candles defer structure-based trailing, not protection.
                q=g.quote(p.symbol);exit=q.bid if side==1 else q.ask
                risk=side*(float(p.price_open)-initial)
                if risk<=0:continue
                gained=side*(exit-float(p.price_open));rr=gained/risk
                RunnerPerformanceTracker.update(row,plan,rr,float(getattr(p,'profit',0)),now)
                row['last_protection_review']={
                    'at_utc':now,'ticket':int(p.ticket),'symbol':p.symbol,
                    'side':'BUY' if side==1 else 'SELL',
                    'quote_bid':float(q.bid),'quote_ask':float(q.ask),
                    'spread':float(q.spread),'price_exit_executable':float(exit),
                    'entry':float(p.price_open),'initial_sl':initial,
                    'live_sl':float(p.sl),'live_tp':float(p.tp),
                    'current_r':round(rr,6),'max_favorable_r_observed':row.get('max_favorable_r'),
                    'net_profit_current':float(getattr(p,'profit',0)),
                    'mfe_recovered':'OBSERVED_AFTER_START_ONLY' if row.get('restored_without_mfe') else 'JOURNAL_OBSERVATIONS_ONLY',
                    'requires_broker_confirmation':True}
                from management_safety import protection_config_warning
                warning=protection_config_warning(g.cfg['management'])
                if warning:
                    row['protection_state']=warning
                    if row.get('protection_configuration_warning')!=warning:
                        row['protection_configuration_warning']=warning
                        g.log.report(p.symbol,'PROTECCIÓN',f'Ticket {p.ticket}: {warning}')
                        g.journal.save()
                elif row.get('protection_configuration_warning'):
                    row.pop('protection_configuration_warning',None)
                    g.journal.save()
                # A wider live stop increases exposure even with profit protection disabled.
                if side*(initial-float(p.sl)) > 1e-8:
                    self.restore_wider_stop(p, row, initial, exit, side, now)
                if now-self.last_stats_save>=10:g.journal.save();self.last_stats_save=now
                if p.symbol in g.journal.data['intents']:continue
                if now-float(row.get('time',getattr(p,'time',now)))<g.cfg['management']['minimum_hold_seconds']:continue
                if now-float(row.get('last_modify',0))<g.cfg['management']['modify_seconds']:continue
                confirm_close=g.cfg['management'].get('breakeven_closed_bar',False)
                floor=g.cfg['management']['breakeven_at_r']
                entry_time=float(row.get('time',getattr(p,'time',now)))
                closed=f.bars[-1] if f and f.bars else None
                confirmed=(not confirm_close or (closed is not None and closed.time>=entry_time and
                           side*(closed.close-float(p.price_open))>=floor*risk))
                row['last_protection_review'].update(required_r=floor,closed_bar_required=confirm_close,
                                                      progress_confirmed=bool(confirmed))
                target_usd = float(plan.get('profit_target_usd') or 0)
                offset=float(g.cfg['management'].get('breakeven_offset_money',0))
                if target_usd and not offset and confirmed and rr>=floor and side * (p.price_open - p.sl) > 0:
                    fees = g.cfg['risk']['round_turn_commission_per_lot'] * p.volume
                    net = float(getattr(p, 'profit', 0)) + float(getattr(p, 'swap', 0)) - fees
                    last_attempt = row.get('target_breakeven_attempt') or {}
                    if net >= target_usd / 2 and now-float(last_attempt.get('at_utc',0)) >= 5:
                        try:
                            sent = g.update_stop(p, p.price_open, tp=p.tp, reason='Mitad de la meta USD: proteger al precio de entrada')
                        except Blocked as exc:
                            # A broker restriction at the entry price must not
                            # prevent the ordinary protection path below.
                            row['target_breakeven_attempt'] = {'at_utc':now,'reason':str(exc)[:250]}
                            g.log.report(p.symbol,'PROTECCIÓN',f'Ticket {p.ticket}: equilibrio de meta pendiente: {exc}')
                            g.journal.save()
                        else:
                            if sent:
                                row.pop('target_breakeven_attempt',None)
                                row['last_modify'] = now
                                g.journal.save()
                                continue
                if structural_runner and f:
                    entry_time=float(row.get('time',getattr(p,'time',now)))
                    reason=runner_exit(plan,frames,side,rr,g.cfg,entry_time=entry_time,now=now)
                    row['exit_review']={'time':now,'entry_time':entry_time,
                        'timeframe':exit_tf,'last_closed_bar':f.bars[-1].time+__import__('trade_review').PERIODS[exit_tf],
                        'post_entry_candle':f.bars[-1].time>=entry_time,'reason':reason or 'Sin invalidación nueva posterior a la entrada'}
                    if reason:
                        if g.close_runner(p,reason):g.reconcile(g.snapshot())
                        continue
                if not target_usd and structural_runner and f and g.cfg['management'].get('extend_targets',False) and rr>=g.cfg['management'].get('extension_min_r',1.8):
                    h1=frames.get('H1')
                    strong=h1 and side*h1.trend>.18 and side*f.trend>.25 and f.extra.get('adx',0)>=22
                    if strong and row.get('last_extension_bar')!=f.bars[-1].time:
                        observed=[v for other in (f,h1) for v,_ in (other.highs if side==1 else other.lows)
                            if side*(v-float(p.tp))>f.atr*.3 and side*(v-exit)>f.atr*.5]
                        row['target_review']={'bar':f.bars[-1].time,'rr':rr,'continuation':bool(strong),'observed_targets':observed[:4]}
                        if observed:
                            extended=min(observed,key=lambda v:side*(v-exit))-side*f.atr*.06
                            if g.update_stop(p,float(p.sl),tp=extended,reason='continuación M15/H1: siguiente pivote observado, SL conservado'):
                                row['last_extension_bar']=f.bars[-1].time;row['last_modify']=now;g.journal.save();continue
                if rr<floor or not confirmed:continue
                # Cover spread/estimated fee; no profit closure at a cent target.
                fee=max(g.cfg['risk']['round_turn_commission_per_lot'],float(row.get('entry_fees_per_lot',0) or 0))*float(p.volume)
                unit=abs(g.profit(p.symbol,side,float(p.volume),float(p.price_open),float(p.price_open)+side))
                noise=max(q.spread*1.5,fee/max(unit,1e-9))
                target=float(p.price_open)+side*noise
                if offset>0:
                    if unit<=0:continue
                    target+=side*offset/unit
                    if side*(exit-target)<=max(q.spread,1e-8):
                        row['protection_state']='Esperando recorrido para proteger el importe elegido'
                        continue
                if structural_runner:
                    entry_time=float(row.get('time',getattr(p,'time',now)))
                    # A structural pivot can improve protection, but must not veto
                    # the configured progress floor after the current quote reaches R.
                    # This uses no historical peak to force an unexecutable stop.
                    progress=g.cfg['management'].get('protect_progress',True)
                    swings=[v for v,t in ((f.lows if side==1 else f.highs)[-10:] if f else ())
                        if t>=entry_time and t>int(plan.get('bar_time',0))
                        and side*(exit-v)>max(f.atr*.3,noise)]
                    if not swings:
                        if not progress:
                            row['protection_state']=f'Runner conserva SL: falta pivote {exit_tf} posterior confirmado';continue
                        reason=f'avance hasta umbral R: cubrir costes estimados sin esperar pivote {exit_tf}'
                        row['protection_state']=f'Candidato de protección de avance; aún sin pivote {exit_tf} posterior'
                    else:
                        swing=max(swings) if side==1 else min(swings)
                        structural=swing-side*max(f.atr*g.cfg['management']['trail_atr'],noise)
                        if (not progress and offset==0) or side*(structural-target)>0:
                            target=structural
                            reason=f'runner: pivote {exit_tf} posterior confirmado; conservar margen ATR'
                        else:
                            reason=f'avance hasta umbral R: cubrir costes estimados; pivote {exit_tf} no mejora protección'
                        row['protection_state']=f'Candidato de protección: avance y pivote {exit_tf} revisados'
                else:
                    reason='pendiente activada: breakeven/trailing de estructura'
                if not structural_runner:
                  if f and rr>=g.cfg['management']['trail_at_r']:
                    swings=[v for v,_ in (f.lows if side==1 else f.highs)[-10:] if side*(exit-v)>max(f.atr*.3,noise)]
                    if swings:
                        swing=max(swings) if side==1 else min(swings)
                        structural=swing-side*max(f.atr*g.cfg['management']['trail_atr'],noise)
                        if side*(structural-target)>0:target=structural
                if side*(target-float(p.sl))>float(g.api.symbol_info(p.symbol).trade_tick_size or .01)*2:
                    if g.update_stop(p,target,reason=reason):
                        row['last_modify']=now
                        row['protection_state']='Protección solicitada; esperando confirmación MT5'
                        g.journal.save()
                else:
                    row['protection_state']='SL vigente en MT5; sin mejora de protección disponible'
            except Blocked as e:
                row=g.journal.data['positions'].get(str(p.ticket))
                if isinstance(row,dict):
                    row['protection_state']='Bloqueada por MT5 o información insuficiente: '+str(e)[:220]
                    row['protection_last_error']={'at_utc':g.clock(),'ticket':int(p.ticket),'reason':str(e)[:250]}
                    if g.clock()-self.last_stats_save>=5:
                        g.journal.save();self.last_stats_save=g.clock()
                g.log.report(p.symbol,'PROTECCIÓN',f'Ticket {p.ticket}: {e}')
