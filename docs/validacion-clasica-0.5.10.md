# AKIRA 0.5.10 · validación del detector M5

La interfaz, el ciclo, la identidad del instalador y los perfiles existentes proceden de la compilación 0.5.1 del commit b8f84aacb39e835e660da5bb9ffe1e0998e8541b. Los recursos del cerebro, las fuentes recientes y las propuestas técnicas de Studio proceden de 0.5.9, commit cefdee86c6b71ca53fe0b16b970f48d9301eba1d.

La alerta confirma una ruptura al cierre M5. Se comparó el movimiento posterior con la mediana del rango verdadero de las doce velas precedentes. El recuento indica qué barrera se tocó primero en las seis velas siguientes. Las alertas tienen ventanas sin solapamiento. Si una vela toca ambas barreras se cuenta como ambigua.

| Histórico | Velas | Continuación | Reversión | Ambas en una vela | Sin cruce |
|---|---:|---:|---:|---:|---:|
| BTC/USDT, 24 nov. a 4 dic. 2025 | 3.106 | 48 | 59 | 4 | 3 |
| ETH/BTC, 10 a 30 ene. 2018 | 5.760 | 12 | 48 | 4 | 2 |

Estos recuentos miden dirección. Para estimar el resultado de órdenes con dinero hacen falta precios de ejecución, costes y deslizamiento del bróker. La casilla de Análisis permite decidir si las nuevas candidatas compiten con las clásicas. Una instalación nueva usa el ciclo clásico y arranca en observación.

Para repetir el recuento, usar `python -m tools.replay_classic_m5 archivo.json --time-unit ms` con filas OHLCV ascendentes. La muestra Feather debe convertirse a las seis columnas indicadas en el módulo y la unidad debe coincidir con la del archivo.

[BTC/USDT · muestra de Freqtrade](https://github.com/freqtrade/freqtrade/blob/d4da5d012d9b8110438ea995671c877f1c848b6e/tests/testdata/BTC_USDT-5m.feather) · [ETH/BTC · muestra de Freqtrade](https://github.com/freqtrade/freqtrade/blob/2022.12/tests/testdata/ETH_BTC-5m.json)

Las ventanas FOMC identifican comunicados programados. La reunión de octubre de 2027 está dedicada a estrategia y la última decisión regular del calendario revisado corresponde al 17 de noviembre. [Calendario oficial revisado](https://www.federalreserve.gov/newsevents/pressreleases/monetary20261112a.htm).
