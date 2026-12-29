# AKIRA 1.0.9 · Vista previa de escritorio

Parte de la revisión 1.0.8 `3e2dff4913b8f15a04687da0e2a1d0dadd4179c0`. La identidad interna de los diarios se conserva para compatibilidad.

[Verificación e instalador de Windows](https://github.com/juanpablo-ordo/akira/actions/workflows/build-windows.yml?query=branch%3Aakira-1.0.9-rendimiento). Usa únicamente el artefacto **AKIRA-1.0.9-instalador-Windows-IA-INCLUIDA** de una ejecución satisfactoria. Los diagnósticos y el ZIP de fuentes no instalan la aplicación. La disponibilidad de los artefactos es temporal.

## Primera comprobación

1. Usa una cuenta demo de MT5 en modo de observación. Al actualizar, revisa la cuenta y el modo guardados antes de conectar el terminal. Un pedido de revisión puede tardar más que el cálculo técnico.
2. Abre **Ajustes → Fuentes y conexiones**. Activa investigación de mercado, noticias, mercados externos, integración de YouTube e investigación de vídeos en segundo plano. Guarda los cambios. Se respetan las opciones desactivadas previamente.
3. En **Fuentes → Directos y estrategias** mira el estado por canal. La detección pública rota dos canales cada 30 segundos cuando hay conexiones libres. YouTube puede limitarla. Una detección vence a los cinco minutos. La tabla de fuentes distingue errores, hora y vigencia.
4. Selecciona una emisión y pulsa **Revisar muestra**. El permiso es para una emisión y se deniega por defecto. La ventana propia de Akira recibe hasta 12 segundos de vídeo y audio públicos. **Detener** descarta el resultado. El cierre de una petición o inferencia en curso puede tardar. No se lee el escritorio, el perfil de navegador ni el micrófono. La transcripción usa Whisper local y puede requerir descargar el modelo. Describir imágenes requiere un modelo visual local compatible en Ollama. Los clips temporales se eliminan al terminar.
5. La pestaña **Estrategias** muestra el escenario M15, el riesgo de extensión M5, fuentes con peso, motivos de bloqueo y planes disponibles. Los nombres de canales y titulares no equivalen a una revisión audiovisual. Las menciones se detectan con palabras clave y pueden equivocarse. Los avisos de saturación vencen a los diez minutos. El índice diario de BTC no se transfiere al oro.
6. En **Ajustes → Operación → Mapa por instrumento**, elige una, dos o tres zonas por dirección. Se conserva el mapa anterior al actualizar. Cada orden sigue sujeta a separación, espacio, riesgo, margen, cotización y dictamen de IA. Habilitar entradas directas permite evaluar runners según la configuración de estrategia. Una cancelación tras activación depende del terminal y del bróker. Varias pendientes pueden activarse antes de esa confirmación.
7. **Ajustes → Apariencia** incluye las formas Alien y Visor, cuatro texturas nuevas y un editor para arrastrar los paneles de Inicio y ordenar las métricas. Usa clic derecho en un botón para cambiar color y forma, o moverlo dentro de un grupo compatible. La distribución se guarda localmente.

## Cómo se evalúa

Se prueban dos hipótesis adicionales cuando hay transcripciones educativas completas relevantes. Una contrasta rupturas con volumen moderado y otra retrocesos en tendencia. Se comparan por familia, activo y dirección, con costes y una muestra posterior separada. La admisión requiere los criterios de `strategy_adaptation.py`, incluidos 40 cierres iniciales y al menos 100 posteriores en 20 días. Las señales externas no proporcionan niveles de ejecución. La precaución por extensión exige un impulso M5 cerrado con volumen elevado y evidencia adicional. No cambia órdenes ya aceptadas.

El ensayo local con ocho respuestas concurrentes y una caché sintética produjo una escritura por lote en lugar de ocho. La prueba de interfaz de dos CPU lógicas usó 80 fuentes y 80 noticias simuladas sin inferencia. Las mediciones locales no incluyen el terminal real ni tiempos de Internet, ni acreditan rentabilidad.

Para repetir las pruebas aisladas con las dependencias instaladas, usa Python 3.11 y asigna `AKIRA_RELEASE_VERSION=1.0.9` en el entorno. Ejecuta `python -m pytest -q tests/test_akira_109.py tests/test_akira_108.py`. La validación completa de Windows corresponde al flujo de GitHub Actions.
