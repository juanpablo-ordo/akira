# AKIRA 0.4.1

## Biblioteca y asistente

En **Ajustes → Fuentes y conexiones → Estado de la biblioteca** puedes ver las doce referencias, los documentos guardados y el estado de cada consulta. **Actualizar conocimiento** inicia una vuelta en segundo plano. Si una referencia falla, la pantalla muestra el motivo y el siguiente reintento. El texto anterior sigue disponible con su fecha. El catálogo prueba páginas de contenido y alternativas autorizadas del editor cuando están disponibles.

El chat local y la llamada pueden recuperar pasajes y fechas de la biblioteca. Para consultar hechos actuales, pídelo explícitamente en el chat o la llamada. La búsqueda web obtiene resultados públicos y muestra sus fuentes. La biblioteca guarda evidencia consultable sin cambiar el modelo instalado. El número de documentos de la memoria incluye materiales de búsquedas y puede ser mayor que las doce referencias del catálogo.

## Migración de operación

Los perfiles de Bitcoin y oro aparecen en **Ajustes → Riesgo**. Al actualizar, cada instrumento empieza heredando la estrategia, el importe de riesgo y el modo de lote anteriores. Los límites globales siguen aplicándose de forma conjunta. Los topes por instrumento limitan el perfil y no se suman al presupuesto de la cuenta. El campo monetario usa la divisa que reporta MT5. El valor cero de un tope opcional deja ese tope sin aplicar.

Cada candidata registra estrategia, versión, instrumento y niveles. AKIRA vuelve a calcular el riesgo con los términos del bróker antes de enviar. Cuando el lote mínimo excede el presupuesto y los datos necesarios están disponibles, la ficha muestra los importes, su diferencia y la candidata evaluada.

**Runner M30** se elige por instrumento y funciona en demo. Evalúa una ruptura, un retest y un cierre confirmatorio de velas M30 cerradas, usando contexto H1 y H4 disponible. Propone una pendiente STOP, con invalidación estructural y objetivo observado. Vence al finalizar las dos siguientes velas M30 y exige que el bróker admita ese vencimiento. Si eliges **Sesión + Runner M30**, el motor también considera las familias técnicas anteriores dentro del presupuesto compartido.

## Cierre e historial

En **Ajustes → Aplicación** puedes elegir cerrar por completo o continuar en la bandeja. La opción de cerrar completamente es la predeterminada. Al ocultar la ventana se termina la llamada. Para seguir operando en segundo plano, AKIRA debe permanecer abierto y conectado a MT5. El inicio con Windows requiere activar su opción.

La aplicación ofrece guardar localmente el texto de las llamadas. La opción está desactivada inicialmente. Al activarla, las siguientes llamadas pueden conservar hasta 500 turnos durante 30 días. En **Historial de llamadas** se pueden leer y borrar las transcripciones. El audio se procesa para la llamada y no se guarda como grabación.

**Estilo de conversación** permite elegir un tono equilibrado, profesional, amigable o divertido para respuestas del chat y la llamada. Los controles de operación y las cifras confirmadas conservan su redacción directa.

## Trazabilidad de la especificación del 30 de noviembre

| Requisito | Alcance y evidencia |
|---|---|
| R-01 y R-03 | Simulación confirma el rechazo de $38 y $51.05 con $25, persistencia independiente y validación con el perfil vigente. Queda comparar con los términos de un bróker concreto en demo. |
| R-02 | Cada instrumento activo tiene su trabajador de indicadores y su estado. La simulación recorre las cuatro combinaciones sin reiniciar el actor y confirma que la protección sigue llamándose. El actor único coordina la ejecución y las consultas a MT5. Queda medir el aislamiento con un bróker en demo. |
| R-04 y R-05 | Se exponen diagnóstico y niveles de candidatas, versión y estrategia por instrumento. Se vuelve a validar al enviar. Queda medir la propagación de cambios en Windows conectado. |
| R-06 | Pruebas de la ruptura y el retest, selección por instrumento y vencimiento M30. Quedan la validación en demo y la evaluación fuera de muestra. |
| R-07 | Espera hasta la primera vela M15 completa después de una pérdida confirmada de la tesis, mediante el historial conciliado del motor. Queda aceptar con reinicio y cambios de sesión en MT5. |
| R-08 | Una respuesta incompleta o inválida puede reintentarse dentro del tiempo asignado. La aprobación sigue requiriendo datos y huella vigentes. |
| R-09 | Actualización de la biblioteca por fuente, conservación de copias anteriores y recuperación de pasajes fechados. La investigación de mercado mantiene estados separados. |
| R-10 y R-11 | Chat y llamada pueden consultar el mismo motor. «Mete una orden» pide instrumento. La petición simple con instrumento presenta una revisión para confirmar en Pendientes. Quedan las confirmaciones de cambios de configuración y cancelaciones por voz. |
| R-12 | Selección persistente de cierre, bandeja, instancia única y aviso de posiciones al salir. Queda probar con una sesión MT5 demo y la bandeja visible. |
| R-13 a R-15 | Se conserva el audio por frases, la interrupción manual y la animación por eventos. La salida automática busca una voz instalada del idioma detectado. Quedan la interrupción al hablar, el control de eco y pruebas con audio real en español, inglés y mandarín. |
| R-16 | Inicio con Windows e historial de llamada opcional con borrado. Se conservan reconciliación, pausa y diagnósticos existentes. Queda aceptar el conjunto con reinicios, pérdidas de red y dispositivos físicos. |

## Entrega

Las pruebas de regresión y la compilación de Windows producen evidencia del candidato. La publicación estable requiere la matriz de aceptación de la especificación y la configuración de firma del propietario. Para recibir una actualización dentro de AKIRA, la instalación base debe reconocer la identidad pública del canal y el paquete publicado debe pasar las verificaciones. Consulta [Canal de actualizaciones](RELEASE_CHANNEL.md).
