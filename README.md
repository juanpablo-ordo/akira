# AKIRA 0.5.2 — reconstrucción limpia (candidato de ingeniería)
Este árbol no reutiliza archivos de la aplicación anterior. La historia Git se conserva para auditoría.
**NO es una entrega operativa ni un reemplazo listo para dinero real.** El núcleo y la UI de diagnóstico trabajan en simulación; no se envían órdenes a MT5. No hay promesas de rentabilidad. No se publica automáticamente en stable.
## Ejecutar
Python 3.12: `python -m unittest discover -s tests -v`. Para la interfaz instalar requirements.txt y ejecutar `python app.py`.
## Diseño
- Configuración independiente y versionada por símbolo, riesgo global y reservas con exclusión mutua.
- Candidatos de continuación bidireccionales, marcos M15/M30/H1/H4, sin datos futuros; protección independiente de revisión IA.
- Revisión estructurada con ID, revisión y expiración; no se considera aprobación por ausencia de datos.
- Adaptador de lectura MT5 opcional, sin envío de órdenes. La UI indica explícitamente el modo de simulación.
- CI Windows: pruebas, empaquetado candidato, smoke test del binario, instalador de evaluación y prueba de instalación. Sin firma ni publicación estable hasta completar criterios.
## Pendiente
Motor MT5 de escritura, conciliación persistente, gestión completa de órdenes, backtesting con costes reales y comparación fuera de muestra, fuentes y heatmaps en directo, gráficos completos, IA neuronal, voz multilingüe, instalación de modelos, actualizador firmado y pruebas de migración. Ver docs/acceptance.md.
