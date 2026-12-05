"""Explicit, expiring local commands shared by text and speech."""
import copy
import re
import threading
import time

from mt5_connection import account_identity


class AssistantControls:
    def __init__(self):
        self.proposals = {}
        self.lock = threading.Lock()

    def reply(self, owner, text, channel):
        words = ' '.join(text.casefold().strip(' .!¡¿?').split())
        # Local chat and speech can launch explicitly named system applications.
        # Only fixed Windows executables are accepted; user text is never executed.
        app = re.fullmatch(r'(?:abre|abrir|abrí) (?:el |la )?(calculadora|bloc de notas|explorador de archivos)', words)
        if app:
            import os
            import subprocess
            from pathlib import Path
            if os.name != 'nt':
                return 'Esta acción necesita Windows.'
            names = {'calculadora':'calc.exe','bloc de notas':'notepad.exe','explorador de archivos':'explorer.exe'}
            windows = Path(os.environ['SystemRoot'])
            folder = windows if app[1] == 'explorador de archivos' else windows / 'System32'
            try:
                subprocess.Popen([str(folder / names[app[1]])], shell=False)
            except OSError as error:
                return f'Windows no pudo abrir {app[1]}: {error}'
            return f'Windows recibió la solicitud para abrir {app[1]}.'
        if re.fullmatch(r'(?:cuáles son |cuantas |cuántas |muestra(?:me)? |muéstrame |qué |que )?(?:mis |las )?(?:operaciones|posiciones|órdenes|ordenes|pendientes)(?: (?:tengo|activas|abiertas|actuales|hay|en mt5))*',words):
            if not owner.bridge.connected:return 'MT5 está desconectado. No puedo confirmar las operaciones actuales.'
            reply=owner.bridge.request({'action':'assistant_snapshot'})
            view=reply.get('snapshot') or {}
            if not view.get('connected'):return 'MT5 todavía no confirmó el estado de tu cuenta.'
            lines=[]
            for key,title in (('positions','Posiciones abiertas'),('orders','Órdenes pendientes')):
                rows=view.get(key) or []
                lines.append(title+' ('+str(len(rows))+')')
                for row in rows[:20]:
                    lines.append(f"#{row.get('ticket')} {row.get('symbol')} · {row.get('volume')} lotes · entrada {row.get('entry')} · SL {row.get('sl')} · TP {row.get('tp')}")
            return '\n'.join(lines)
        order=re.fullmatch(r'(?:mete|pon|coloca|envía|envia) (?:una? |la )?(compra|venta|pendiente|orden)(?: pendiente)? (?:en |de |para )?(bitcoin|btc|oro|xau)(?: ahora)?',words)
        cancel = re.fullmatch(r'(?:cancela|retira) (?:la )?pendiente(?: número)? #?([0-9]+)', words)
        change = re.fullmatch(r'(activa|desactiva) (btc|bitcoin|oro|xau|m30 (?:en|para) (?:bitcoin|btc|oro|xau))', words)
        pause = words in ('pausa las entradas','pausa nuevas entradas','pausa la operativa')
        confirm = words == 'confirmo la acción'
        if not (order or cancel or change or pause or confirm or words=='descarta la acción'):
            return None
        now = time.monotonic()
        with self.lock:
            self.proposals = {k:v for k,v in self.proposals.items() if v['until'] > now}
            previous = self.proposals.pop(channel, None)
        if words == 'descarta la acción':
            return 'Acción descartada.'
        view = owner.view
        identity = account_identity(view.get('account') or {})
        if not all(identity) or not owner.bridge.connected:
            return 'Conecta la cuenta en MT5 para revisar esta acción.'
        revision = int((view.get('configuration') or {}).get('revision') or 0)
        binding = {'action_account':identity,'action_revision':revision}
        if confirm:
            if not previous:
                return 'La confirmación caducó o no hay ninguna acción pendiente.'
            if previous['binding'] != binding:
                return 'Cambió la cuenta o la configuración. Solicita la acción de nuevo.'
            if 'path' in previous:
                from studio_controller import ConfigSnapshot
                draft = ConfigSnapshot(copy.deepcopy(owner.cfg))
                section,symbol,*field = previous['path']
                if field:
                    draft[section][symbol][field[0]] = previous['value']
                else:
                    draft[section][symbol] = previous['value']
                accepted = owner.save(draft,action_binding=binding)
                return 'Cambio solicitado. Ajustes mostrará el resultado del motor.' if accepted else 'El cambio no se pudo solicitar.'
            result = owner.bridge.request({**previous['cmd'], **binding})
            if previous['cmd']['action']=='assistant_plan':
                from decision_brain import trade_result_text
                return trade_result_text(result)
            return str(result.get('detail') or result.get('error') or ('Entradas pausadas.' if result.get('ok') else 'Solicitud sin confirmar.'))
        proposal = {'until':now+45,'binding':binding}
        if order:
            if view.get('paused') or view.get('mode')!='trade':return 'Las entradas están pausadas o en modo de observación.'
            symbol='BTCUSDm' if order[2] in ('bitcoin','btc') else 'XAUUSDm'
            side={'compra':1,'venta':-1}.get(order[1])
            result=owner.bridge.request({'action':'preview_assistant_order','symbol':symbol,'side':side,**binding})
            if not result.get('ok'):return result.get('error') or 'Sin candidata vigente para esta solicitud.'
            proposal['cmd']=result['cmd']
            summary=result['summary']
        elif pause:
            proposal['cmd'] = {'action':'pause','paused':True}
            summary = 'Pausar nuevas entradas en esta cuenta'
        elif cancel:
            ticket = int(cancel[1])
            row = next((r for r in view.get('orders',()) if r.get('ticket')==ticket and r.get('owned')),None)
            if not row:
                return 'Ese ticket no figura entre las pendientes de AKIRA en la cuenta conectada.'
            fields = ('ticket','symbol','magic','type','entry','sl','tp','volume','time')
            proposal['cmd'] = {'action':'cancel_pending','ticket':ticket,'expected_order':{k:row.get(k) for k in fields}}
            summary = f'Retirar la pendiente #{ticket} de {row["symbol"]}, entrada {row["entry"]:g}'
        else:
            enabled = change[1] == 'activa'
            prefix = 'XAU' if change[2].endswith(('oro','xau')) else 'BTC'
            symbols = [s for s in owner.cfg['symbols'] if s.upper().startswith(prefix)]
            if len(symbols)!=1:
                return 'Elige el símbolo concreto en Ajustes.'
            symbol = symbols[0]
            if change[2].startswith('m30'):
                if not enabled:
                    return 'Elige la estrategia de reemplazo en Ajustes de riesgo.'
                proposal.update(path=('instrument_risk',symbol,'strategy'),value='RUNNER_M30')
                summary = f'Seleccionar Runner M30 para {symbol}, disponible en demo'
            else:
                proposal.update(path=('symbols',symbol),value=enabled)
                summary = f'{"Activar" if enabled else "Desactivar"} nuevas entradas de {symbol}'
        with self.lock:
            self.proposals[channel] = proposal
        return summary+'. Para autorizarlo en los próximos 45 segundos, di o escribe «confirmo la acción».'
