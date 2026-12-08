# Recorrido de aceptación de la candidata 0.5.8

Código: b09cc6ffd5b60d84bb83c0a3ae9478b4483007f4. Estas comprobaciones no están aprobadas por aparecer aquí. Registrar versión, SHA256 del EXE, Windows, hardware, escala de pantalla, terminal y modo de cuenta. Las pruebas automáticas y sintéticas existentes no sustituyen este recorrido físico.

## Evidencia por incidencia

Conservar caso, pasos, resultado esperado, resultado observado, hora, registro y captura o video. Quitar claves, números de cuenta y datos personales antes de compartir. Si falla un caso, registrar primero su causa; reinstalar o recompilar sin diagnóstico no acredita corrección. Una nueva configuración o un modelo reparado no requiere cambiar el EXE.

## Instalación y conservación de datos

1. Verificar SHA256 del EXE contra SHA256.txt del mismo artefacto. Instalar sobre un perfil de Windows de prueba sin datos anteriores; confirmar nombre AKIRA, logo y acceso directo. Registrar tiempo, descarga y espacio libre.
2. Abrir sin MT5 conectado. Debe mostrar desconexión y motivos comprensibles, sin cifras de ejemplo ni señales inventadas. En Chat, enviar Hola y una segunda pregunta relacionada; comprobar respuesta y continuidad.
3. Cerrar y volver a abrir. Comprobar conversación, modelo y preferencias. Reinstalar la misma candidata sobre el perfil de prueba: conversaciones y ajustes deben conservarse y modelos válidos deben reutilizarse.
4. Comprobar reparación de un componente en un perfil de prueba con copia de respaldo. La CI ya incluye un modelo Whisper deliberadamente truncado; no alterar archivos de la instalación de uso habitual para repetirlo.
5. Actualización firmada, migración desde cada versión compatible, desinstalación conservando datos y rollback son casos separados. No marcarlos aprobados por instalar dos veces la candidata.

## Audio, dispositivos y llamada

6. Conectar micrófono y altavoz o auriculares identificables. Actualizar inventario y seleccionar ambos por nombre. La lista debe preservar la selección y señalar un endpoint desconectado sin sustituirlo silenciosamente.
7. Ejecutar prueba de micrófono seleccionado. Registrar RMS en silencio y con habla. El silencio y un clic breve no deben iniciar una respuesta. Esta comprobación usa el dispositivo local; la ruta sintética de CI no usa micrófono.
8. Seleccionar español y una voz Windows detectada en español. Dictar una frase, revisar el texto y reproducir una respuesta por la salida elegida. Registrar texto, idioma, voz y dispositivo observados; no confundir una WAV generada con sonido audible.
9. Pulsar Stop durante captura, durante reconocimiento y antes de que un turno en cola empiece. Deben cesar las acciones propias del turno y no aparecer voz tardía de una respuesta cancelada. Comprobar que la aplicación continúa utilizable.
10. Conversar cinco turnos y cambiar de tema; cerrar llamada, abrir otra y volver al chat. Registrar por separado tiempo de captura, reconocimiento, generación y primer sonido, con varias muestras. Evaluar cortes, eco y naturalidad por escucha.
11. Repetir entrada y salida con inglés y mandarín disponibles. La ausencia de una voz debe producir diagnóstico, no una voz de otro idioma presentada como correcta. Validar AUTO y cambio de idioma por separado.
12. Probar reconexión de dispositivos y minimizar/restaurar. El micrófono no debe seguir escuchando desde la bandeja. La conversación local por turnos y el modo Azure experimental tienen capacidades diferentes; no dar por aprobado full-duplex, AEC o equivalencia con la voz de referencia.

## Diseño y controles

13. Comparar cada sección con el boceto a igual resolución y escala. Registrar por módulo tipografía, iconos, colores, espaciado, densidad, gráficos, estados y controles. Una captura correcta de Inicio no aprueba Apariencia, Informes ni Voz.
14. Recorrer las 15 páginas y redimensionar Inicio a 900, 1024 y 1440 px, además de la resolución real del usuario. Buscar cortes, superposiciones, fondos blancos y textos ilegibles. Medir fluidez del cerebro y consumo en reposo y durante conversación.
15. Crear, renombrar, abrir, archivar y restaurar una conversación de prueba. Adjuntar texto compatible y retirarlo con X. Probar PDF de texto y un formato no admitido: debe haber resultado o diagnóstico claro. Imágenes y videos requieren validar su ruta visual y herramientas; no marcar análisis audiovisual completo por seleccionar el archivo.
16. Configurar PIN de prueba y revelar importes con PIN incorrecto y correcto. Revisar Inicio, Cuenta, registros y exportaciones por separado; la máscara y el PIN de revelado no cifran todos los datos ni garantizan privacidad de texto libre.
17. Recorrer controles de revisión, pausa, piloto, informes, registros y notificaciones. Cada acción debe tener resultado observable. Las preferencias visuales no deben modificar riesgo ni autorización.

## MT5 y gestión en demo

18. Usar exclusivamente una cuenta DEMO de prueba identificada localmente en MT5. Confirmar terminal, servidor, moneda, permisos y modo en AKIRA. Una cuenta REAL detectada no constituye autorización de prueba. Mantener un registro independiente de la sesión.
19. Comprobar las cuatro combinaciones de BTC y XAU activados. Cambiar riesgo y estrategia de un instrumento, reiniciar y verificar que el otro no cambia. Probar mercado cerrado y fallo de IA aislados.
20. Repetir los escenarios históricos de presupuesto 25, 38 y 51.05 USD con contratos y precios registrados. El diagnóstico debe distinguir pérdida al SL, costes, lote mínimo y margen; no debe elevar presupuesto para alcanzar un lote. Registrar también divisa y conversión aplicadas.
21. Con nuevas entradas pausadas, generar candidatas M30, H1 y H4, comprobar marco de origen, Entry, SL, TP, vencimiento y datos usados. Cambiar configuración y comprobar invalidación de propuestas anteriores. El ranking no equivale a probabilidad de éxito validada.
22. Probar rechazo por exposición opuesta, marco duplicado, presupuesto agregado y límite de pendientes. Las regresiones con bróker ficticio ya cubren estos contratos; confirmar su comportamiento en la demo sin usar exposición externa o real.
23. En una sesión demo autorizada, verificar envío, aceptación, rechazo y conciliación. Ante timeout o resultado desconocido, no debe reenviar a ciegas. Revisar journal, órdenes y deals del bróker antes y después de reiniciar.
24. Verificar protección por estrategia, SL monotónico, break even, trailing, parciales y cooldown con registros del bróker. Probar desconexión y recuperación, sin ampliar riesgo ni desarmar la protección de posiciones ya colocadas. Las funciones opt-in deben conservar su estado.
25. Pausar durante análisis y comprobar que una propuesta vieja no se envía después de reanudar. Comprobar emergencia, retirada explícita de pendientes propias y cierre ordenado como acciones distintas; pausar entradas no cierra posiciones.

## Estrategias, rendimiento y decisión de recompilar

26. Guardar datos y configuración utilizados en replay, ticks y estudio fuera de muestra. Incluir costes, deslizamiento, gaps, muestra y reglas de selección; separar entrenamiento, calibración y evaluación.
27. Registrar beneficio neto, drawdown, expectativa, factor de beneficio, costes y número de operaciones, además de aciertos. No ajustar sobre la muestra de evaluación para anunciar una mejora ni prometer ganancias futuras.
28. Cerrar un requisito únicamente con evidencia del commit y artefacto correctos. Si cambia documentación, configuración o datos de una prueba, no recompilar el programa. Si falla red o un modelo, diagnosticar/reparar ese componente y repetir la prueba pertinente.
29. Recompilar cuando una corrección cambie bytes del paquete, tras sintaxis, pruebas de regresión y revisión de interfaz aplicables. Reutilizar componentes con hash válido. Probar instalación y actualización con el mismo EXE y SHA256.
30. Mantener la candidata como borrador mientras haya P0 abiertos, voz física sin verificar, brechas de fidelidad visual o aceptación operativa incompleta. Una instalación aprobada no acredita todos los casos anteriores ni rentabilidad.
