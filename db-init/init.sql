-- Tabla principal de lecturas de temperatura
CREATE TABLE IF NOT EXISTS temperatura_lecturas (
    id           SERIAL PRIMARY KEY,
    ciudad       VARCHAR(100)   NOT NULL,
    temperatura  NUMERIC(5, 2)  NOT NULL,
    unidad       VARCHAR(10)    NOT NULL DEFAULT '°C',
    latitud      NUMERIC(9, 6)  NOT NULL,
    longitud     NUMERIC(9, 6)  NOT NULL,
    instancia    VARCHAR(20)    NOT NULL,
    leida_en     TIMESTAMPTZ    NOT NULL DEFAULT NOW()
);

-- Índice para consultas rápidas por ciudad y tiempo
CREATE INDEX IF NOT EXISTS idx_ciudad_tiempo ON temperatura_lecturas (ciudad, leida_en DESC);

-- Vista resumen por ciudad
CREATE OR REPLACE VIEW resumen_temperatura AS
SELECT
    ciudad,
    DATE(leida_en AT TIME ZONE 'America/Tegucigalpa') AS fecha,
    ROUND(MIN(temperatura)::NUMERIC, 2)  AS temp_min,
    ROUND(MAX(temperatura)::NUMERIC, 2)  AS temp_max,
    ROUND(AVG(temperatura)::NUMERIC, 2)  AS temp_promedio,
    COUNT(*)                              AS total_lecturas
FROM temperatura_lecturas
GROUP BY ciudad, DATE(leida_en AT TIME ZONE 'America/Tegucigalpa')
ORDER BY fecha DESC, ciudad;
