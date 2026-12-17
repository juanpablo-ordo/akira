"""Explicit, expiring local commands shared by text and speech."""
import copy
import re
import threading
import time

from mt5_connection import account_identity


class AssistantControls:
    def __init__(self):
        self.recent = {}
        self.proposals = {}
        self.lock = threading.Lock()

    def remember_origin(self,channel,origin):
        with self.lock:
            if len(self.recent)>=128:
                self.recent.pop(next(iter(self.recent)))
            self.recent[channel]=origin

    def reply(self, owner, text, channel):
        words = ' '.join(text.casefold().strip(' .!¡¿?').split())
        if words in ('borra la memoria web','confirmo borrar memoria web','que aprendiste de internet','qué aprendiste de internet'):
            from dual_assistant import notes_command
            with self.lock:
                key='web:'+channel
                if words=='borra la memoria web':
                    self.proposals[key]={'until':time.monotonic()+45}
                    return 'Para borrar los fragmentos guardados di «confirmo borrar memoria web» en los próximos 45 segundos.'
                if words=='confirmo borrar memoria web' and self.proposals.pop(key,{}).get('until',0)<=time.monotonic():
                    return 'Solicita primero el borrado en este chat o llamada.'
            return notes_command(owner.assistant.memory,words)
        from pc_actions import desktop_reply,shortcut_request
        if words=='confirmo abrir la aplicacion' or words=='confirmo abrir la aplicación':
            with self.lock:
                item=self.proposals.pop('app:'+channel,None)
            if not item or item['until']<=time.monotonic() or shortcut_request(item['text'])!=item['shortcut']:
                return 'Vuelve a pedir la aplicación. No hay un acceso directo confirmado y vigente.'
            import os
            try:
                os.startfile(str(item['shortcut'][0]))
                return 'Windows recibió la solicitud para abrir '+item['shortcut'][0].stem+'.'
            except OSError:
                return 'Windows no pudo abrir ese acceso directo.'
        shortcut=shortcut_request(text)
        if shortcut:
            with self.lock:
                self.proposals['app:'+channel]=dict(until=time.monotonic()+45,text=text,shortcut=shortcut)
            return 'Abrir el acceso directo '+shortcut[0].stem+' de AKIRA Apps. Si confías en él, di «confirmo abrir la aplicación» en 45 segundos.'
        if words=='descarta la acción':
            with self.lock:
                self.proposals.pop('app:'+channel,None)
                self.proposals.pop('web:'+channel,None)
        local = desktop_reply(owner,text)
        if local is not None:
            if local.startswith('Modelo local configurado'):
                with self.lock:
                    previous=self.recent.get(channel)
                return local+(' Respuesta anterior en este canal: '+previous+'.' if previous else '')
            self.remember_origin(channel,'control directo')
            return local
        cancel = re.fullmatch(r'(?:cancela|retira) (?:la )?pendiente(?: número)? #?([0-9]+)', words)
        change = re.fullmatch(r'(activa|desactiva) (btc|bitcoin|oro|xau|m30 (?:en|para) (?:bitcoin|btc|oro|xau))', words)
        pause = words in ('pausa las entradas','pausa nuevas entradas','pausa la operativa')
        confirm = words == 'confirmo la acción'
        if not (cancel or change or pause or confirm or words=='descarta la acción'):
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
            return str(result.get('detail') or result.get('error') or ('Entradas pausadas.' if result.get('ok') else 'Solicitud sin confirmar.'))
        proposal = {'until':now+45,'binding':binding}
        if pause:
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
