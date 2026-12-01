# AKIRA 0.4.2

## Supervisión del Stop Loss

En posiciones propias gestionadas, AKIRA compara el SL actual del bróker con el inicial registrado incluso antes del umbral de protección de ganancias. Si el primero es más lejano y el nivel original sigue siendo ejecutable, solicita recuperarlo mediante las comprobaciones habituales del bróker y conserva el objetivo. El motor registra el precio, ambos niveles y el resultado de la solicitud. La conciliación de MT5 confirma el cambio. Si el mercado ya cruzó el nivel, conserva la protección existente y vuelve a comprobar cuando el precio se recupera. Esto puede limitar una exposición adicional. El precio de ejecución depende del mercado y del bróker.

La revisión de cierres incluye las diferencias observadas en los niveles y la advertencia de una configuración de beneficios prácticamente inactiva. El informe de una captura nueva identifica la versión y el commit de entrega. Al abrir datos anteriores, la versión de entrega puede figurar como desconocida.

## Reentrada después de una pérdida

Si una nueva orden límite repite el instrumento, dirección y familia de la última operación perdedora en las últimas 24 horas y la tendencia H4 sigue en contra, el motor exige una confirmación M5 posterior a la pérdida. La vela debe estar cerrada y vigente, superar el extremo de la anterior y mostrar impulso alineado. Una puntuación técnica alta o más presupuesto no sustituye esta confirmación. La comprobación se aplica a candidatas y se repite al enviar.

## Chat y llamada

Se puede solicitar «pausa nuevas entradas», «cancela la pendiente 12345», «activa BTC», «desactiva oro» o «activa M30 para oro». AKIRA describe la acción y espera «confirmo la acción» en el mismo chat o llamada durante 45 segundos. «Descarta la acción» la elimina. El motor comprueba la cuenta, la revisión de configuración y los niveles de la pendiente cuando corresponde. El resultado de guardar ajustes aparece en Ajustes. El cierre de posiciones y las órdenes nuevas mantienen su flujo específico.

Durante una llamada activa, el micrófono puede distinguir una intervención frente a la señal que AKIRA reproduce localmente. La comparación se realiza en memoria con muestras recientes. Silenciar y finalizar siguen disponibles. La prueba automática usa audio sintético con eco y una segunda señal independiente. Quedan las mediciones acústicas de latencia, calidad y eco en equipos físicos, la evaluación continua español/inglés/mandarín y la aceptación con un bróker demo del propietario.

## Entrega y verificación pendiente

La biblioteca y la migración se mantienen desde la 0.4.1. El candidato de desarrollo se distribuye como artefacto de Windows. El canal estable requiere la firma Ed25519 y el certificado Authenticode del propietario, además de la aceptación en demo y con dispositivos físicos indicada en [la matriz de la especificación](AKIRA_0.4.1.md). La rentabilidad requiere resultados prospectivos independientes con costes reales de ejecución.
