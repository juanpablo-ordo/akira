# AKIRA 0.5.2 — reconstrucción limpia, edición de evaluación
No copia código o recursos de la aplicación anterior; historia Git conservada. No es una versión completa ni un robot para dinero real.
Incluye UI Qt nueva, lectura MT5, indicadores, gráficos de velas, perfiles independientes, núcleo de riesgo simulado, replay causal básico, profundidad pública y eventos de liquidación de Bybit, noticias Fed, chat con servidor local configurado por el usuario, voz nativa Windows, reportes, bandeja y verificación criptográfica de manifiesto.
El instalador de evaluación no incluye modelo neuronal ni credenciales de actualización. No envía ni modifica operaciones. No acredita ganancias o equivalencia con 0.5.1. Ver docs/acceptance.md.
## Pruebas
Python 3.12: python -m unittest discover -s tests -v. Instalar requirements.txt y ejecutar python app.py. CI compila y prueba el instalador Windows, no publica stable.
## Fuentes
https://bybit-exchange.github.io/docs/v5/market/orderbook
https://bybit-exchange.github.io/docs/v5/websocket/public/all-liquidation
https://www.mql5.com/en/docs/python_metatrader5/mt5copyratesfrompos_py

### Actualizaciones de Cleanroom
Los instaladores antiguos no son compatibles para ejecución automática. El manifiesto firmado debe contener product=AKIRA.CleanRoom.Preview, versión posterior, tamaño, SHA256, origen autorizado y certificado Authenticode de confianza. El usuario debe confirmar el cierre y la instalación; se respalda la configuración local y se exige cuenta MT5 sin exposición. No se publica stable desde este workflow de evaluación.
