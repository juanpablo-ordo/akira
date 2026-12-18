"""Local desktop commands. Only direct user turns reach this module."""
import http.client
import ipaddress
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from conversation_core import folded

APPS = {'calculadora':'calc.exe', 'bloc de notas':'notepad.exe',
        'explorador de archivos':'explorer.exe', 'paint':'mspaint.exe',
        'administrador de tareas':'Taskmgr.exe'}
LINKS = {'bluetooth':'ms-settings:bluetooth', 'sonido':'ms-settings:sound',
         'configuracion':'ms-settings:', 'spotify':'spotify:',
         'youtube':'https://www.youtube.com/', 'navegador':'https://www.google.com/',
         'pantalla':'ms-settings:display', 'impresoras':'ms-settings:printers',
         'wifi':'ms-settings:network-wifi','ajustes de camara':'ms-settings:privacy-webcam',
         'calendario':'https://calendar.google.com/', 'gmail':'https://mail.google.com/',
         'whatsapp':'whatsapp:', 'discord':'discord:'}
MEDIA = {'sube el volumen':0xaf, 'baja el volumen':0xae,
         'alterna el silencio':0xad, 'siguiente cancion':0xb0,
         'cancion anterior':0xb1, 'pausa o reanuda la musica':0xb3}
COLORS = {'rojo':[255,0,0], 'azul':[0,0,255], 'verde':[0,255,0],
          'morado':[160,0,255], 'rosa':[255,30,90], 'blanco':[255,255,255]}


def wled(address, action):
    try:
        ip = ipaddress.IPv4Address(address)
        if not any(ip in ipaddress.IPv4Network(net) for net in
                   ('10.0.0.0/8','172.16.0.0/12','192.168.0.0/16')):
            raise ValueError()
    except ValueError:
        return 'Indica la IP privada de tu controlador WLED en Ajustes de IA y guarda los cambios.'
    conn = http.client.HTTPConnection(str(ip), timeout=2)
    def request(payload=None):
        body = None if payload is None else json.dumps(payload)
        conn.request('GET' if body is None else 'POST','/json/state',body,{'Content-Type':'application/json'})
        reply = conn.getresponse()
        if reply.status != 200:
            raise ValueError()
        data = json.loads(reply.read(65536))
        if not isinstance(data,dict):
            raise ValueError()
        return data
    try:
        previous = request()
        if type(previous.get('on')) is not bool or not isinstance(previous.get('seg'),list):
            raise ValueError()
        if action == 'estado':
            return 'Las luces están encendidas.' if previous['on'] else 'Las luces están apagadas.'
        change = {'on':action!='apaga'}
        if action=='fiesta':
            change['ps']=1
        if action.startswith('brillo '):
            change['bri']=round(int(action.split()[1])*255/100)
        if action in COLORS:
            change['seg'] = [{'id':0,'fx':0,'col':[COLORS[action]]}]
        request(change)
        current = request()
        if current.get('on') is not change['on']:
            raise ValueError()
        if action=='fiesta':
            if current.get('ps')!=1:
                return 'No se confirmó el modo fiesta. Revisa la escena 1 en WLED.'
            return 'WLED confirmó la escena 1 del modo fiesta.'
        if 'bri' in change:
            if current.get('bri')!=change['bri']:
                raise ValueError()
            return 'WLED confirmó el brillo al '+action.split()[1]+' %.'
        if action in COLORS:
            segment = next(s for s in current['seg'] if s['id']==0)
            if segment['col'][0][:3]!=COLORS[action] or segment.get('fx')!=0:
                raise ValueError()
            return 'WLED confirmó el color '+action+' en el primer segmento.'
        return 'WLED confirmó el encendido.' if change['on'] else 'WLED confirmó el apagado.'
    except (OSError, http.client.HTTPException, ValueError, TypeError, KeyError, IndexError, StopIteration):
        return 'No pude verificar el estado de las luces. Revisa la dirección y la conexión de WLED.'
    finally:
        conn.close()


def desktop_reply(owner,text):
    raw = ' '.join(text.strip(' .!¡¿?').split())
    raw = re.sub(r'^(?:(?:oye |hey )?akira[, ¿]+)?(?:por favor[, ]+)?(?:(?:me )?puedes |podrías |quiero que )?', '',raw,flags=re.I)
    raw = re.sub(r'[, ]+por favor$','',raw,flags=re.I)
    words = folded(raw)
    words=re.sub(r'^(?:podrias |puedes |me puedes )?(?:abrirme|abrime|abreme|abrir|abre|iniciar|inicia|lanzar|lanza) (?:mi |el |la )?(?:aplicacion de |app de )?(?:whats ?app|wasap|guasap)(?: en (?:mi |la )?(?:pc|computadora))?$','abre whatsapp',words)
    words=re.sub(r'^(abre|abrir|abreme|inicia|abrirme) mi ',r'\1 ',words)
    if words in ('modo fiesta','activa el modo fiesta','pon modo fiesta','pon el modo fiesta','pongan modo fiesta'):
        return wled(owner.cfg['assistant'].get('wled_ip',''),'fiesta')
    brightness=re.fullmatch(r'(?:pon|ajusta|baja|sube) (?:el )?brillo de (?:las )?luces (?:a|al) ([1-9][0-9]?|100) ?(?:%|por ciento)',words)
    if brightness:
        return wled(owner.cfg['assistant'].get('wled_ip',''),'brillo '+brightness[1])
    if words in ('que modelo usas','que modelo estas usando','estas usando qwen','usas qwen','que ia usas'):
        settings = owner.cfg['assistant']
        runtime = owner.assistant._managed_model
        if not runtime.enabled():
            return 'El motor local administrado está desactivado. No puedo verificar qué modelo usa el servidor externo.'
        name = Path(settings['local_runtime_model']).name
        last = getattr(runtime,'last_generated_model','')
        return ('Modelo local configurado: '+name+'. '+('Última generación local verificada en esta sesión: '+last+'.' if last else
                'Todavía no he verificado una generación local en esta sesión.')+
                (' Segunda opinión automática activada para consultas complejas cuando ambos modelos están disponibles.' if settings.get('dual_assistant',True) else ' Segunda opinión desactivada.')+
                ' Las acciones directas de Windows no necesitan el modelo.')
    if words in ('que puedes controlar','que puedes hacer en mi pc','ayuda de dispositivos'):
        return ('Puedo abrir '+', '.join([*APPS,*LINKS])+', crear carpetas en Documentos y consultar dispositivos de audio. '
                'Prueba «sube el volumen», «siguiente canción» o «pon las luces en azul» si tienes WLED configurado. «Modo fiesta» usa la escena 1. Para otra aplicación, guarda un acceso directo de confianza en Documents/AKIRA Apps y pide «abre» seguido del nombre sin acentos.')
    lights = re.fullmatch(r'(enciende|apaga|prende|estado de) (?:las )?luces',words)
    color = re.fullmatch(r'(?:pon|ponme|cambia) (?:las )?luces (?:en |a |de color )?('+'|'.join(COLORS)+')',words)
    if lights or color:
        action = color[1] if color else lights[1].split()[0]
        return wled(owner.cfg['assistant'].get('wled_ip',''),action)
    folder = re.fullmatch(r'(?:crea|crear|creame|créame) (?:una |la )?carpeta (?:llamada |con el nombre )?(.+)',raw,re.I)
    if folder:
        name = folder[1]
        if (not re.fullmatch(r'[\w -]{1,64}',name) or
                re.fullmatch(r'(?i)con|prn|aux|nul|com[0-9]|lpt[0-9]',name)):
            return 'Elige un nombre corto, sin rutas ni caracteres especiales.'
        try:
            base = Path.home()/'Documents'
            if not base.is_dir():
                return 'No encontré la carpeta Documents del usuario.'
            (base/name).mkdir()
        except FileExistsError:
            return 'Ya existe ese nombre en Documentos. No cambié nada.'
        except OSError:
            return 'No pude crear la carpeta en Documentos.'
        return 'Creé la carpeta '+name+' en Documentos.'
    app = re.fullmatch(r'(?:abre|abrir|abreme|abri|inicia|abras) (?:el |la )?(.+)', words)
    devices = words in ('que dispositivos de audio tengo','lista los dispositivos de audio','que microfonos tengo')
    if not (devices or words in MEDIA or (app and app[1] in (*APPS,*LINKS))):
        return None
    if sys.platform!='win32':
        return 'Esta acción necesita Windows.'
    try:
        if devices:
            from PySide6.QtMultimedia import QMediaDevices
            def names(items):
                return ', '.join(x.description() for x in items[:6]) or 'ninguno'
            return 'Micrófonos: '+names(QMediaDevices.audioInputs())+'. Salidas: '+names(QMediaDevices.audioOutputs())+'.'
        if words in MEDIA:
            import ctypes
            key = ctypes.windll.user32.keybd_event
            key(MEDIA[words],0,0,0)
            key(MEDIA[words],0,2,0)
            return 'Envié el control multimedia a Windows.'
        if app[1] in LINKS:
            try:
                os.startfile(LINKS[app[1]])
            except OSError:
                if app[1]!='whatsapp':raise
                os.startfile('https://web.whatsapp.com/')
                return 'Windows no pudo iniciar WhatsApp de escritorio. Solicité abrir WhatsApp Web en tu navegador.'
        else:
            windows = Path(os.environ['SystemRoot'])
            base = windows if app[1]=='explorador de archivos' else windows/'System32'
            subprocess.Popen([str(base/APPS[app[1]])],shell=False)
        return 'Windows recibió la solicitud para abrir '+app[1]+'.'
    except (OSError,ImportError,RuntimeError,KeyError):
        return 'No pude completar la solicitud. Comprueba la instalación y los dispositivos en Windows.'


def shortcut_request(text):
    if sys.platform!='win32':
        return None
    name=re.fullmatch(r'(?:akira[, ]+)?(?:abre|inicia) ([a-z0-9 ]{1,48})',folded(text).strip(' .!?'))
    if not name or name[1] in (*APPS,*LINKS):
        return None
    shortcut=Path.home()/'Documents'/'AKIRA Apps'/(name[1]+'.lnk')
    try:
        import hashlib
        if shortcut.is_file() and not shortcut.is_symlink() and shortcut.stat().st_size<1024*1024:
            return shortcut,hashlib.sha256(shortcut.read_bytes()).digest()
    except OSError:
        pass
    return None
