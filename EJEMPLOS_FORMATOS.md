# Ejemplos de los 3 Formatos de Schema

Usando datos reales de **Crédito Regional** (tasa 30 días PESOS a 27.5% TNA).

---

## 1. SQL (INSERT statements)

```sql
-- Insertar banco
INSERT INTO bancos (codigo, nombre_completo, tipo, sitio_web, activo)
VALUES ('CREDITOREGIONAL', 'Banco de Crédito Regional', 'privado', 
        'https://www.creditoregional.com.ar', TRUE);

-- Insertar tasa
INSERT INTO tasas_bancarias (
    scraping_id,
    fecha_scraping,
    banco_codigo,
    banco_nombre,
    url_fuente,
    source_type,
    grupo_producto,
    tipo_producto,
    moneda,
    plazo_min,
    plazo_max,
    plazo_promedio,
    plazo_texto,
    tna,
    tea,
    tem,
    monto_min,
    monto_max,
    monto_bonificado,
    tipo_persona,
    segmento_cliente,
    cliente_banco,
    canal,
    incremento_digital,
    capitalizacion,
    precancelacion_permitida,
    renovacion_automatica,
    tasa_especial,
    vigencia_desde,
    vigencia_hasta,
    vigencia_texto,
    activo
) VALUES (
    'abc-def-123-456-789',                          -- scraping_id
    '2025-12-11 18:48:41',                          -- fecha_scraping
    'CREDITOREGIONAL',                              -- banco_codigo
    'Banco de Crédito Regional',                    -- banco_nombre
    'https://www.creditoregional.com.ar/CRInstitucional/comisiones-gastos-tasas#content5-ks',
    'html_table',                                   -- source_type
    'plazo_fijo',                                   -- grupo_producto
    'Plazo Fijo WEB',                               -- tipo_producto
    'PESOS',                                        -- moneda
    30,                                             -- plazo_min
    30,                                             -- plazo_max
    30,                                             -- plazo_promedio
    '30 días',                                      -- plazo_texto
    27.50,                                          -- tna
    31.25,                                          -- tea
    NULL,                                           -- tem
    10000,                                          -- monto_min (asumido)
    NULL,                                           -- monto_max (sin límite)
    NULL,                                           -- monto_bonificado
    'fisica',                                       -- tipo_persona (asumido)
    'privado',                                      -- segmento_cliente (asumido)
    'ambos',                                        -- cliente_banco
    'web',                                          -- canal (asumido por "WEB")
    0.50,                                           -- incremento_digital (asumido)
    'vencimiento',                                  -- capitalizacion
    TRUE,                                           -- precancelacion_permitida
    FALSE,                                          -- renovacion_automatica
    TRUE,                                           -- tasa_especial (es WEB)
    '2025-12-11',                                   -- vigencia_desde
    NULL,                                           -- vigencia_hasta
    '11/12/2025',                                   -- vigencia_texto
    TRUE                                            -- activo
);

-- Tasa sin canal digital (sucursal)
INSERT INTO tasas_bancarias (...) VALUES (
    'abc-def-123-456-790',
    '2025-12-11 18:48:41',
    'CREDITOREGIONAL',
    'Banco de Crédito Regional',
    'https://www.creditoregional.com.ar/CRInstitucional/comisiones-gastos-tasas#content5-ks',
    'html_table',
    'plazo_fijo',
    'Plazo Fijo',                                   -- sin "WEB"
    'PESOS',
    30,
    30,
    30,
    '30 días',
    27.50,
    31.25,
    NULL,
    10000,
    NULL,
    NULL,
    'fisica',
    'privado',
    'ambos',
    'sucursal',                                     -- canal sucursal
    0,                                              -- sin incremento digital
    'vencimiento',
    TRUE,
    FALSE,
    FALSE,                                          -- NO es especial (sucursal)
    '2025-12-11',
    NULL,
    '11/12/2025',
    TRUE
);
```

**Consultas útiles:**

```sql
-- Mejor tasa PESOS a 30 días por banco
SELECT banco_nombre, canal, tna, tea, vigencia_desde
FROM tasas_bancarias
WHERE moneda = 'PESOS'
  AND plazo_min <= 30 AND plazo_max >= 30
  AND activo = TRUE
ORDER BY tea DESC;

-- Diferencial digital (WEB vs Sucursal)
SELECT 
    banco_codigo,
    plazo_min,
    plazo_max,
    MAX(CASE WHEN canal = 'web' THEN tea END) as tea_web,
    MAX(CASE WHEN canal = 'sucursal' THEN tea END) as tea_sucursal,
    MAX(CASE WHEN canal = 'web' THEN tea END) - 
    MAX(CASE WHEN canal = 'sucursal' THEN tea END) as diferencial
FROM tasas_bancarias
WHERE moneda = 'PESOS' AND activo = TRUE
GROUP BY banco_codigo, plazo_min, plazo_max;
```

---

## 2. JSON Normalizado (nuevo schema)

```json
{
  "metadata": {
    "scraping_id": "abc-def-123-456-789",
    "timestamp": "2025-12-11T18:48:41.229745",
    "banco": {
      "codigo": "CREDITOREGIONAL",
      "nombre": "Banco de Crédito Regional",
      "tipo": "privado",
      "cuit": "30123456789"
    },
    "fuente": {
      "url": "https://www.creditoregional.com.ar/CRInstitucional/comisiones-gastos-tasas#content5-ks",
      "tipo": "html_table",
      "fecha_publicacion": "2025-12-11"
    }
  },
  "tasas": [
    {
      "id_interno": "creditoregional_pesos_30d_web_20251211_001",
      
      "producto": {
        "grupo": "plazo_fijo",
        "tipo": "Plazo Fijo WEB",
        "condiciones_especiales": [
          "canal_digital",
          "tasa_competitiva"
        ]
      },
      
      "financiero": {
        "moneda": "PESOS",
        "tna": 27.50,
        "tea": 31.25,
        "tem": null,
        "capitalizacion": "vencimiento",
        "metodo_calculo": "simple"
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
        "bonificado_desde": null,
        "moneda": "ARS"
      },
      
      "segmentacion": {
        "tipo_persona": "fisica",
        "tipo_persona_opciones": ["fisica", "juridica"],
        "segmento_cliente": "privado",
        "segmento_opciones": ["privado", "publico"],
        "cliente_banco": "ambos",
        "canal": "web",
        "canales_disponibles": ["web", "sucursal"],
        "incremento_digital": 0.50
      },
      
      "condiciones": {
        "precancelacion_permitida": true,
        "renovacion_automatica": false,
        "tasa_especial": true,
        "promocion_texto": "Tasa promocional para nuevos clientes"
      },
      
      "vigencia": {
        "desde": "2025-12-11",
        "hasta": null,
        "texto": "11/12/2025",
        "estado": "vigente"
      }
    },
    {
      "id_interno": "creditoregional_pesos_30d_sucursal_20251211_002",
      
      "producto": {
        "grupo": "plazo_fijo",
        "tipo": "Plazo Fijo",
        "condiciones_especiales": []
      },
      
      "financiero": {
        "moneda": "PESOS",
        "tna": 27.00,
        "tea": 30.63,
        "tem": null,
        "capitalizacion": "vencimiento",
        "metodo_calculo": "simple"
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
        "bonificado_desde": null,
        "moneda": "ARS"
      },
      
      "segmentacion": {
        "tipo_persona": "fisica",
        "tipo_persona_opciones": ["fisica", "juridica"],
        "segmento_cliente": "privado",
        "segmento_opciones": ["privado", "publico"],
        "cliente_banco": "ambos",
        "canal": "sucursal",
        "canales_disponibles": ["web", "sucursal"],
        "incremento_digital": 0.0
      },
      
      "condiciones": {
        "precancelacion_permitida": true,
        "renovacion_automatica": false,
        "tasa_especial": false,
        "promocion_texto": null
      },
      
      "vigencia": {
        "desde": "2025-12-11",
        "hasta": null,
        "texto": "11/12/2025",
        "estado": "vigente"
      }
    }
  ]
}
```

**Nota:** Este JSON incluye:
- Todas las tasas extraídas del scraping (WEB y sucursal)
- Metadata de origen (URL, tipo de fuente, fecha)
- Opciones disponibles para cada campo (tipos de persona, segmentos, canales)
- Información de vigencia clara
- IDs internos únicos para cada tasa

---

## 3. CSV Extendido (Excel-friendly)

```csv
scraping_id,fecha_scraping,banco_codigo,banco_nombre,grupo_producto,tipo_producto,moneda,plazo_min,plazo_max,plazo_texto,tna,tea,tem,monto_min,monto_max,monto_bonificado,tipo_persona,segmento_cliente,cliente_banco,canal,incremento_digital,capitalizacion,precancelacion,renovacion_auto,tasa_especial,vigencia_desde,vigencia_hasta,vigencia_texto,url_fuente,source_type,condiciones_especiales
abc-def-123-456-789,2025-12-11 18:48:41,CREDITOREGIONAL,Banco de Crédito Regional,plazo_fijo,Plazo Fijo WEB,PESOS,30,30,30 días,27.50,31.25,,10000,,,,fisica,privado,ambos,web,0.50,vencimiento,TRUE,FALSE,TRUE,2025-12-11,,11/12/2025,https://www.creditoregional.com.ar/CRInstitucional/comisiones-gastos-tasas#content5-ks,html_table,canal_digital;tasa_competitiva
abc-def-123-456-789,2025-12-11 18:48:41,CREDITOREGIONAL,Banco de Crédito Regional,plazo_fijo,Plazo Fijo,PESOS,30,30,30 días,27.50,31.25,,10000,,,,fisica,privado,ambos,sucursal,0.00,vencimiento,TRUE,FALSE,FALSE,2025-12-11,,11/12/2025,https://www.creditoregional.com.ar/CRInstitucional/comisiones-gastos-tasas#content5-ks,html_table,
abc-def-123-456-789,2025-12-11 18:48:41,CREDITOREGIONAL,Banco de Crédito Regional,plazo_fijo,Plazo Fijo,PESOS,45,45,45 días,25.50,28.54,,10000,,,,fisica,privado,ambos,sucursal,0.00,vencimiento,TRUE,FALSE,FALSE,2025-12-11,,11/12/2025,https://www.creditoregional.com.ar/CRInstitucional/comisiones-gastos-tasas#content5-ks,html_table,
abc-def-123-456-789,2025-12-11 18:48:41,CREDITOREGIONAL,Banco de Crédito Regional,plazo_fijo,Plazo Fijo,PESOS,60,60,60 días,23.50,25.93,,10000,,,,fisica,privado,ambos,sucursal,0.00,vencimiento,TRUE,FALSE,FALSE,2025-12-11,,11/12/2025,https://www.creditoregional.com.ar/CRInstitucional/comisiones-gastos-tasas#content5-ks,html_table,
abc-def-123-456-789,2025-12-11 18:48:41,CREDITOREGIONAL,Banco de Crédito Regional,plazo_fijo,Plazo Fijo,PESOS,90,90,90 días,21.50,23.31,,10000,,,,fisica,privado,ambos,sucursal,0.00,vencimiento,TRUE,FALSE,FALSE,2025-12-11,,11/12/2025,https://www.creditoregional.com.ar/CRInstitucional/comisiones-gastos-tasas#content5-ks,html_table,
abc-def-123-456-789,2025-12-11 18:48:41,CREDITOREGIONAL,Banco de Crédito Regional,plazo_fijo,Plazo Fijo,PESOS,120,120,120 días,19.50,20.80,,10000,,,,fisica,privado,ambos,sucursal,0.00,vencimiento,TRUE,FALSE,FALSE,2025-12-11,,11/12/2025,https://www.creditoregional.com.ar/CRInstitucional/comisiones-gastos-tasas#content5-ks,html_table,
```

**Visualizado en Excel/Spreadsheet:**

| scraping_id | fecha_scraping | banco_codigo | tipo_producto | moneda | plazo_min | plazo_max | tna | tea | canal | incremento_digital | tasa_especial | vigencia_desde |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| abc-def-123... | 2025-12-11 | CREDITOREGIONAL | Plazo Fijo WEB | PESOS | 30 | 30 | 27.50 | 31.25 | web | 0.50 | TRUE | 2025-12-11 |
| abc-def-123... | 2025-12-11 | CREDITOREGIONAL | Plazo Fijo | PESOS | 30 | 30 | 27.50 | 31.25 | sucursal | 0.00 | FALSE | 2025-12-11 |
| abc-def-123... | 2025-12-11 | CREDITOREGIONAL | Plazo Fijo | PESOS | 45 | 45 | 25.50 | 28.54 | sucursal | 0.00 | FALSE | 2025-12-11 |
| ... | ... | ... | ... | ... | ... | ... | ... | ... | ... | ... | ... | ... |

---

## 4. Comparativa de Ventajas

### SQL
✅ Consultas complejas y filtros combinados  
✅ Transacciones y integridad referencial  
✅ Histórico de cambios fácil  
✅ Escalable a millones de registros  
❌ Requiere DB + setup inicial  
❌ Menos portátil que JSON  

### JSON
✅ Estructura flexible (nullable fields)  
✅ Fácil de versionear en Git  
✅ Preserva todos los datos originales  
✅ Ideal para APIs REST  
❌ Menos eficiente para búsquedas complejas  
❌ Mayor tamaño de archivo  

### CSV
✅ Compatible con Excel/Sheets  
✅ Fácil de importar a cualquier lado  
✅ Legible por cualquiera  
❌ Difícil representar datos nested  
❌ Sin tipos explícitos  

---

## 5. Migración (cómo pasar del formato actual)

**De formato actual a nuevo:**

```python
import json
import csv
from datetime import datetime
import uuid

def migrate_json_to_new_schema(old_json_path, new_json_path):
    """Migra JSON actual a nuevo schema"""
    
    with open(old_json_path) as f:
        old = json.load(f)
    
    new = {
        "metadata": {
            "scraping_id": str(uuid.uuid4()),
            "timestamp": old.get("timestamp", datetime.now().isoformat()),
            "banco": {
                "codigo": old.get("banco", "").upper(),
                "nombre": BANCO_NAMES.get(old.get("banco"), old.get("banco")),
                "tipo": "privado"  # Inferir si es posible
            },
            "fuente": {
                "url": old.get("source_url", old.get("url", "")),
                "tipo": old.get("source_type", "html"),
                "fecha_publicacion": old.get("vigencia", "")
            }
        },
        "tasas": []
    }
    
    # Migrar tasas
    for currency, rates in old.get("currencies", {}).items():
        for rate in rates:
            new_rate = {
                "id_interno": f"{old['banco']}_{currency}_{rate['plazo_min']}d_{datetime.now().strftime('%Y%m%d')}",
                "producto": {
                    "grupo": "plazo_fijo",
                    "tipo": rate.get("tipo", "Plazo Fijo"),
                    "condiciones_especiales": extract_conditions(rate.get("tipo", ""))
                },
                "financiero": {
                    "moneda": currency,
                    "tna": rate.get("tna"),
                    "tea": rate.get("tea"),
                    "tem": rate.get("tem"),
                    "capitalizacion": infer_capitalizacion(rate.get("tipo", ""))
                },
                "plazo": {
                    "min_dias": rate.get("plazo_min"),
                    "max_dias": rate.get("plazo_max"),
                    "promedio_dias": rate.get("plazo_promedio"),
                    "texto": rate.get("plazo", "")
                },
                "montos": {
                    "min": extract_monto(rate.get("tipo", "")),
                    "max": None,
                    "bonificado_desde": None,
                    "moneda": "ARS" if currency == "PESOS" else "USD"
                },
                "segmentacion": {
                    "tipo_persona": infer_tipo_persona(rate.get("tipo", "")),
                    "segmento_cliente": infer_segmento(rate.get("tipo", "")),
                    "cliente_banco": "ambos",
                    "canal": infer_canal(rate.get("tipo", "")),
                    "incremento_digital": 0.5 if "WEB" in rate.get("tipo", "").upper() else 0.0
                },
                "condiciones": {
                    "precancelacion_permitida": None,
                    "renovacion_automatica": None,
                    "tasa_especial": is_special_rate(rate.get("tipo", ""))
                },
                "vigencia": {
                    "desde": parse_date(rate.get("vigencia", "")),
                    "hasta": None,
                    "texto": rate.get("vigencia", "")
                }
            }
            new["tasas"].append(new_rate)
    
    with open(new_json_path, 'w') as f:
        json.dump(new, f, indent=2, ensure_ascii=False)
    
    return new_json_path

# Funciones auxiliares
def extract_conditions(tipo_text):
    conditions = []
    if "WEB" in tipo_text.upper():
        conditions.append("canal_digital")
    if "especial" in tipo_text.lower() or "promo" in tipo_text.lower():
        conditions.append("tasa_promocional")
    if "sector público" in tipo_text.lower():
        conditions.append("sector_publico")
    return conditions

def infer_canal(tipo_text):
    if "WEB" in tipo_text.upper():
        return "web"
    if "ATM" in tipo_text.upper():
        return "atm"
    if "Home" in tipo_text or "home" in tipo_text:
        return "home_banking"
    return "sucursal"

def infer_tipo_persona(tipo_text):
    if "jurídica" in tipo_text.lower() and "humana" in tipo_text.lower():
        return "ambas"
    if "jurídica" in tipo_text.lower():
        return "juridica"
    return "fisica"

def infer_segmento(tipo_text):
    if "sector público" in tipo_text.lower():
        return "publico"
    if "sector privado" in tipo_text.lower() or "privado" in tipo_text.lower():
        return "privado"
    return "privado"  # default
```

---

¿Querés que implemente esta migración en algún scraper específico como ejemplo piloto?
