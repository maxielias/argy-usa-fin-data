# Schema Global para Tasas Bancarias

## 1. Análisis de Campos Actuales vs Campos Faltantes

### Campos ya capturados
- `banco`: nombre del banco
- `moneda`: PESOS, DÓLARES, etc.
- `plazo_min`, `plazo_max`, `plazo_promedio`: rango de días
- `tna`: Tasa Nominal Anual
- `tea`: Tasa Efectiva Anual
- `tipo`: categoría del producto (Plazo Fijo, Plazo Fijo WEB, etc.)
- `vigencia`: fecha de vigencia de las tasas
- `timestamp`: momento del scraping
- `url`, `source_type`, `source_url`: metadatos de origen

### Campos identificados pero NO capturados (existen en fuentes)
- `tipo_persona`: física, jurídica (Banco Chubut lo menciona: "PERSONAS HUMANAS/JURIDICAS")
- `segmento_cliente`: público, privado, empleados públicos (Banco Chubut: "Sector Público", "Sector Privado")
- `canal`: sucursal, web, app, ATM, home banking (Crédito Regional: "WEB", Banco Chubut: "Canales")
- `monto_min`, `monto_max`: umbrales de montos (algunos scrapers los detectan en HTML pero no parsean)
- `cliente_banco`: cliente/no cliente, nuevo/existente
- `capitalizacion`: mensual, trimestral, al vencimiento
- `precancelacion_permitida`: boolean
- `renovacion_automatica`: boolean
- `condiciones_especiales`: array de strings (bonificaciones, promociones, etc.)
- `grupo_producto`: plazo fijo tradicional, UVA, dólar linked, etc.
- `tasa_especial`: boolean (indica si aplica condición especial)
- `monto_bonificado`: monto desde el cual se aplica bonificación
- `incremento_digital`: porcentaje adicional por canal digital

---

## 2. Schema SQL Normalizado

### Tabla Principal: `tasas_bancarias`

```sql
CREATE TABLE tasas_bancarias (
    -- Identificación
    id                      SERIAL PRIMARY KEY,
    scraping_id             UUID NOT NULL,              -- Agrupa tasas del mismo scraping
    fecha_scraping          TIMESTAMP NOT NULL,
    
    -- Banco y Fuente
    banco_codigo            VARCHAR(50) NOT NULL,       -- código normalizado (ej: CREDITOREGIONAL)
    banco_nombre            VARCHAR(200),               -- nombre completo
    url_fuente              TEXT,
    source_type             VARCHAR(50),                -- html_table, pdf, api, etc.
    
    -- Producto
    grupo_producto          VARCHAR(100),               -- plazo_fijo, uva, dolar_linked, etc.
    tipo_producto           VARCHAR(200),               -- Plazo Fijo, Plazo Fijo WEB, etc.
    condiciones_especiales  JSONB,                      -- array de strings con promo/bonif
    
    -- Moneda y Plazo
    moneda                  VARCHAR(20) NOT NULL,       -- PESOS, DOLARES, UVA
    plazo_min               INTEGER,                    -- días
    plazo_max               INTEGER,                    -- días
    plazo_promedio          INTEGER,                    -- calculado o explícito
    plazo_texto             VARCHAR(100),               -- "30 días", "30-60 días"
    
    -- Tasas
    tna                     NUMERIC(10, 4),             -- Tasa Nominal Anual
    tea                     NUMERIC(10, 4),             -- Tasa Efectiva Anual
    tem                     NUMERIC(10, 4),             -- Tasa Efectiva Mensual (si existe)
    
    -- Montos
    monto_min               NUMERIC(15, 2),             -- mínimo en moneda local
    monto_max               NUMERIC(15, 2),             -- máximo (NULL = sin límite)
    monto_bonificado        NUMERIC(15, 2),             -- desde qué monto aplica bonificación
    
    -- Segmentación
    tipo_persona            VARCHAR(20),                -- fisica, juridica, ambas
    segmento_cliente        VARCHAR(50),                -- privado, publico, empleados, etc.
    cliente_banco           VARCHAR(20),                -- cliente, no_cliente, nuevo, ambos
    
    -- Canal
    canal                   VARCHAR(50),                -- sucursal, web, app, atm, home_banking
    incremento_digital      NUMERIC(5, 2),              -- % adicional por canal digital
    
    -- Condiciones Financieras
    capitalizacion          VARCHAR(30),                -- mensual, trimestral, vencimiento
    precancelacion_permitida BOOLEAN,
    renovacion_automatica   BOOLEAN,
    tasa_especial           BOOLEAN DEFAULT FALSE,      -- indica si es tasa promocional
    
    -- Vigencia
    vigencia_desde          DATE,
    vigencia_hasta          DATE,
    vigencia_texto          VARCHAR(100),               -- texto original (ej: "10.12.2025")
    
    -- Auditoría
    activo                  BOOLEAN DEFAULT TRUE,
    fecha_creacion          TIMESTAMP DEFAULT NOW(),
    fecha_actualizacion     TIMESTAMP DEFAULT NOW(),
    
    -- Índices
    INDEX idx_banco_moneda (banco_codigo, moneda),
    INDEX idx_plazo (plazo_min, plazo_max),
    INDEX idx_scraping (scraping_id),
    INDEX idx_fecha_scraping (fecha_scraping),
    INDEX idx_vigencia (vigencia_desde, vigencia_hasta)
);
```

### Tablas Complementarias (opcional, si querés normalizar más)

```sql
-- Catálogo de bancos
CREATE TABLE bancos (
    codigo          VARCHAR(50) PRIMARY KEY,
    nombre_completo VARCHAR(200),
    cuit            VARCHAR(20),
    tipo            VARCHAR(50),        -- privado, público, cooperativo
    sitio_web       TEXT,
    activo          BOOLEAN DEFAULT TRUE
);

-- Catálogo de condiciones especiales
CREATE TABLE condiciones_especiales (
    id              SERIAL PRIMARY KEY,
    tasa_id         INTEGER REFERENCES tasas_bancarias(id),
    tipo_condicion  VARCHAR(100),       -- bonificacion, promo_nuevos, descuento_empleados
    descripcion     TEXT,
    vigencia_desde  DATE,
    vigencia_hasta  DATE
);

-- Histórico de cambios de tasas
CREATE TABLE tasas_historico (
    id              SERIAL PRIMARY KEY,
    tasa_id         INTEGER REFERENCES tasas_bancarias(id),
    campo           VARCHAR(50),
    valor_anterior  TEXT,
    valor_nuevo     TEXT,
    fecha_cambio    TIMESTAMP DEFAULT NOW()
);
```

---

## 3. Schema JSON Normalizado (para archivos)

```json
{
  "metadata": {
    "scraping_id": "uuid-v4",
    "timestamp": "2025-12-11T18:48:41.229745",
    "banco": {
      "codigo": "CREDITOREGIONAL",
      "nombre": "Banco de Crédito Regional",
      "tipo": "privado"
    },
    "fuente": {
      "url": "https://www.creditoregional.com.ar/...",
      "tipo": "html_table",
      "fecha_publicacion": "2025-12-11"
    }
  },
  "tasas": [
    {
      "id_interno": "creditoregional_pesos_30d_web_20251211",
      
      "producto": {
        "grupo": "plazo_fijo",
        "tipo": "Plazo Fijo WEB",
        "condiciones_especiales": ["canal_digital", "bonificacion_nuevos"]
      },
      
      "financiero": {
        "moneda": "PESOS",
        "tna": 27.5,
        "tea": 31.25,
        "tem": null,
        "capitalizacion": "vencimiento"
      },
      
      "plazo": {
        "min_dias": 30,
        "max_dias": 30,
        "promedio_dias": 30,
        "texto": "30 días"
      },
      
      "montos": {
        "min": 10000,
        "max": null,
        "bonificado_desde": 100000,
        "moneda": "ARS"
      },
      
      "segmentacion": {
        "tipo_persona": "fisica",
        "segmento_cliente": "privado",
        "cliente_banco": "ambos",
        "canal": "web",
        "incremento_digital": 0.5
      },
      
      "condiciones": {
        "precancelacion_permitida": true,
        "renovacion_automatica": false,
        "tasa_especial": false
      },
      
      "vigencia": {
        "desde": "2025-12-11",
        "hasta": null,
        "texto": "11/12/2025"
      }
    }
  ]
}
```

---

## 4. Schema CSV Unificado (para exports/Excel)

| Campo | Tipo | Ejemplo | Descripción |
|-------|------|---------|-------------|
| `scraping_id` | UUID | abc-123 | Agrupa tasas del mismo scraping |
| `fecha_scraping` | DATETIME | 2025-12-11 18:48 | Momento del scraping |
| `banco_codigo` | STRING | CREDITOREGIONAL | Código normalizado |
| `banco_nombre` | STRING | Banco de Crédito Regional | Nombre completo |
| `grupo_producto` | STRING | plazo_fijo | Categoría general |
| `tipo_producto` | STRING | Plazo Fijo WEB | Tipo específico |
| `moneda` | STRING | PESOS | Moneda |
| `plazo_min` | INT | 30 | Días mínimos |
| `plazo_max` | INT | 30 | Días máximos |
| `tna` | DECIMAL | 27.50 | Tasa Nominal Anual |
| `tea` | DECIMAL | 31.25 | Tasa Efectiva Anual |
| `tem` | DECIMAL | NULL | Tasa Efectiva Mensual |
| `monto_min` | DECIMAL | 10000 | Monto mínimo |
| `monto_max` | DECIMAL | NULL | Monto máximo |
| `tipo_persona` | STRING | fisica | física/jurídica/ambas |
| `segmento_cliente` | STRING | privado | público/privado/empleados |
| `cliente_banco` | STRING | ambos | cliente/no_cliente/nuevo/ambos |
| `canal` | STRING | web | sucursal/web/app/atm/home |
| `incremento_digital` | DECIMAL | 0.50 | % adicional digital |
| `capitalizacion` | STRING | vencimiento | mensual/trimestral/vencimiento |
| `precancelacion_permitida` | BOOL | TRUE | Permite cancelación anticipada |
| `tasa_especial` | BOOL | FALSE | Indica tasa promocional |
| `vigencia_desde` | DATE | 2025-12-11 | Fecha inicio vigencia |
| `vigencia_hasta` | DATE | NULL | Fecha fin vigencia |
| `url_fuente` | STRING | https://... | URL de la fuente |
| `condiciones_especiales` | STRING | canal_digital;bonif_nuevos | Array como string separado por ; |

---

## 5. Recomendaciones de Implementación

### Fase 1: Extender scrapers actuales
1. **Parsear montos**: Extraer `monto_min`/`monto_max` cuando aparezcan en tablas (ej: "desde $10.000").
2. **Identificar tipo_persona**: Detectar keywords como "personas humanas", "jurídicas", "empresas".
3. **Detectar canal**: Parsear "WEB", "ATM", "Home Banking", "Sucursal" del tipo o descripción.
4. **Segmentar cliente**: Buscar "sector público", "sector privado", "empleados".

### Fase 2: Normalizar salidas
1. Actualizar `save_outputs()` en cada scraper para generar JSON con schema completo.
2. Usar campos opcionales (NULL) para datos no disponibles.
3. Mantener retrocompatibilidad con CSV actual (agregar columnas nuevas al final).

### Fase 3: Base de datos (opcional)
1. Crear DB PostgreSQL con schema propuesto.
2. Script de importación: JSON → SQL.
3. API REST para consultas avanzadas (filtros combinados).

### Fase 4: Enriquecimiento
1. **Scraping adicional**: Buscar en letra chica de PDFs campos faltantes (monto_min, precancelación).
2. **Cruce de fuentes**: Combinar datos de tabla HTML + PDF descargable del mismo banco.
3. **Validación**: Calcular TEA desde TNA y plazo; alertar si difiere más de X%.

---

## 6. Ejemplo de Migración de Datos Actuales

```python
def migrate_old_to_new_schema(old_json):
    """Convierte JSON actual a nuevo schema completo"""
    return {
        "metadata": {
            "scraping_id": str(uuid.uuid4()),
            "timestamp": old_json["timestamp"],
            "banco": {
                "codigo": old_json["banco"],
                "nombre": BANCO_NAMES.get(old_json["banco"], old_json["banco"]),
                "tipo": "privado"  # inferir o hardcodear
            },
            "fuente": {
                "url": old_json["url"],
                "tipo": old_json["source_type"],
                "fecha_publicacion": old_json.get("vigencia", "")
            }
        },
        "tasas": [
            {
                "id_interno": f"{old_json['banco']}_{rate['moneda']}_{rate['plazo_min']}d_{datetime.now().strftime('%Y%m%d')}",
                "producto": {
                    "grupo": "plazo_fijo",
                    "tipo": rate.get("tipo", "Plazo Fijo"),
                    "condiciones_especiales": extract_conditions(rate["tipo"])
                },
                "financiero": {
                    "moneda": rate["moneda"],
                    "tna": rate["tna"],
                    "tea": rate["tea"],
                    "tem": None,
                    "capitalizacion": "vencimiento"
                },
                "plazo": {
                    "min_dias": rate["plazo_min"],
                    "max_dias": rate["plazo_max"],
                    "promedio_dias": rate["plazo_promedio"],
                    "texto": rate["plazo"]
                },
                "montos": {
                    "min": extract_monto_min(rate),  # parsear de 'tipo' o None
                    "max": None,
                    "bonificado_desde": None,
                    "moneda": "ARS" if rate["moneda"] == "PESOS" else "USD"
                },
                "segmentacion": {
                    "tipo_persona": infer_tipo_persona(rate["tipo"]),
                    "segmento_cliente": infer_segmento(rate["tipo"]),
                    "cliente_banco": "ambos",
                    "canal": infer_canal(rate["tipo"]),
                    "incremento_digital": None
                },
                "condiciones": {
                    "precancelacion_permitida": None,
                    "renovacion_automatica": None,
                    "tasa_especial": "WEB" in rate["tipo"] or "especial" in rate["tipo"].lower()
                },
                "vigencia": {
                    "desde": parse_vigencia(rate.get("vigencia")),
                    "hasta": None,
                    "texto": rate.get("vigencia", "")
                }
            }
            for rate in old_json["currencies"].get("PESOS", []) + old_json["currencies"].get("DÓLARES", [])
        ]
    }
```

---

## 7. Casos de Uso del Schema Completo

### Consultas SQL avanzadas posibles:
```sql
-- Mejores tasas PESOS a 90 días para personas físicas, clientes del banco
SELECT banco_nombre, tna, tea, canal, vigencia_desde
FROM tasas_bancarias
WHERE moneda = 'PESOS'
  AND plazo_min <= 90 AND plazo_max >= 90
  AND tipo_persona IN ('fisica', 'ambas')
  AND cliente_banco IN ('cliente', 'ambos')
  AND activo = TRUE
ORDER BY tea DESC
LIMIT 10;

-- Comparar tasas por canal (sucursal vs digital)
SELECT banco_codigo, canal, AVG(tea) as tea_promedio
FROM tasas_bancarias
WHERE moneda = 'PESOS' AND plazo_min = 30 AND plazo_max = 30
GROUP BY banco_codigo, canal
ORDER BY tea_promedio DESC;

-- Detectar bonificaciones por monto
SELECT banco_nombre, monto_min, monto_bonificado, 
       tna, tea, 
       (tea - LAG(tea) OVER (PARTITION BY banco_codigo ORDER BY monto_min)) as diferencia_tea
FROM tasas_bancarias
WHERE monto_bonificado IS NOT NULL
ORDER BY banco_codigo, monto_min;
```

---

## 8. Prioridades de Implementación

### Alta prioridad (implementar ahora):
- ✅ `tipo_persona` (física/jurídica) - muchos bancos lo distinguen
- ✅ `segmento_cliente` (público/privado) - Banco Chubut, Santa Cruz lo usan
- ✅ `canal` (web/sucursal/ATM) - Crédito Regional, Chubut lo tienen
- ✅ `monto_min`/`monto_max` - varios scrapers ven el texto pero no parsean

### Media prioridad (próxima iteración):
- `cliente_banco` - algunos bancos diferencian cliente/no cliente
- `tasa_especial` - marcar promos y bonificaciones
- `capitalizacion` - importante para cálculo real
- `incremento_digital` - cuantificar beneficio digital

### Baja prioridad (opcional):
- `precancelacion_permitida` - requiere leer términos y condiciones
- `renovacion_automatica` - ídem
- `condiciones_especiales` - texto libre, difícil parsear automáticamente

---

## Conclusión

Este schema permite:
1. **Capturar todos los parámetros** actuales y futuros de tasas bancarias
2. **Comparar manzanas con manzanas** (mismo plazo, tipo persona, canal, etc.)
3. **Detectar oportunidades** (mejores tasas para tu perfil específico)
4. **Analizar tendencias** (evolución de tasas, diferencial digital, etc.)
5. **Escalar fácilmente** (agregar nuevos bancos o campos sin romper nada)

¿Querés que implemente la migración de los scrapers actuales al nuevo schema?
