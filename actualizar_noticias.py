#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
actualizar_noticias.py
Sistema automatizado de actualidad, ahorro y consejos prácticos de electricidad en Valencia
para los clientes de ElectricistaValencia.Com.

Descarga noticias reales desde Google News RSS sobre actualidad eléctrica, iluminación LED,
ahorro lumínico, automatismos, domótica, cuadros eléctricos, electrodomésticos, reformas y
mantenimiento en Valencia y la Comunidad Valenciana.

Incluye un motor de clasificación inteligente por palabras clave que analiza tanto el titular
como la descripción de cada noticia para asignarla al servicio específico más adecuado de
ElectricistaValencia.Com, y aplica la regla de respaldo hacia https://www.electricistavalencia.com/servicios
cuando la noticia trata un tema eléctrico general sin encaje específico.
"""

from __future__ import annotations

import datetime
import email.utils
import hashlib
import html
import json
import os
import re
import ssl
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from typing import Any, Dict, List, Optional, Tuple


# ==============================================================================
# CATÁLOGO COMPLETO DE URLS REALES DE SERVICIOS EN ELECTRICISTAVALENCIA.COM
# ==============================================================================

URL_INICIO = "https://www.electricistavalencia.com/"
URL_SERVICIOS = "https://www.electricistavalencia.com/servicios"
URL_CONTACTO = "https://www.electricistavalencia.com/contacto-electricista"
URL_BARRIOS = "https://www.electricistavalencia.com/Barrios"

SERVICIOS_WEB: Dict[str, Dict[str, str]] = {
    "cambiar_enchufe": {
        "nombre": "Reparar y Cambiar Enchufes",
        "boton": "Ver servicio: Reparar o Cambiar Enchufes",
        "url": "https://www.electricistavalencia.com/servicios/cambiar-enchufe",
    },
    "cambiar_interruptor": {
        "nombre": "Cambiar Interruptores y Mecanismos",
        "boton": "Ver servicio: Cambiar Interruptores",
        "url": "https://www.electricistavalencia.com/servicios/cambiar-interruptor",
    },
    "cambiar_lampara": {
        "nombre": "Instalar Lámparas y Puntos de Luz",
        "boton": "Ver servicio: Instalar Lámparas",
        "url": "https://www.electricistavalencia.com/servicios/cambiar-lampara",
    },
    "reparar_timbre": {
        "nombre": "Reparar Timbre y Avisadores",
        "boton": "Ver servicio: Reparar Timbre",
        "url": "https://www.electricistavalencia.com/servicios/reparar-timbre",
    },
    "cambiar_ventilador": {
        "nombre": "Instalar Ventilador de Techo",
        "boton": "Ver servicio: Instalar Ventilador",
        "url": "https://www.electricistavalencia.com/servicios/cambiar-ventilador",
    },
    "cambiar_horno": {
        "nombre": "Instalación y Conexión de Horno Eléctrico",
        "boton": "Ver servicio: Instalación de Horno",
        "url": "https://www.electricistavalencia.com/servicios/cambiar-horno",
    },
    "cambiar_vitroceramica": {
        "nombre": "Instalación de Vitrocerámica e Inducción",
        "boton": "Ver servicio: Instalación de Vitrocerámica",
        "url": "https://www.electricistavalencia.com/servicios/cambiar-vitroceramica",
    },
    "cambiar_extractor": {
        "nombre": "Instalación de Extractor y Campana de Cocina",
        "boton": "Ver servicio: Instalación de Extractor",
        "url": "https://www.electricistavalencia.com/servicios/cambiar-extractor-cocina",
    },
    "luz_led": {
        "nombre": "Iluminación LED, Cocina y Luces de Emergencia",
        "boton": "Ver servicio: Iluminación LED y Luces de Emergencia",
        "url": "https://www.electricistavalencia.com/servicios/cambiar-luz-led-cocina",
    },
    "aire_acondicionado": {
        "nombre": "Instalación de Aire Acondicionado y Climatización",
        "boton": "Ver servicio: Instalar Aire Acondicionado",
        "url": "https://www.electricistavalencia.com/servicios/aire-acondicionado",
    },
    "cuadro_electrico": {
        "nombre": "Actualizar Cuadro Eléctrico General y Protecciones",
        "boton": "Ver servicio: Actualizar Cuadro Eléctrico",
        "url": "https://www.electricistavalencia.com/servicios/cuadro-electrico",
    },
    "urgencias": {
        "nombre": "Electricista de Urgencias en Valencia",
        "boton": "Ver servicio: Urgencias Eléctricas",
        "url": "https://www.electricistavalencia.com/servicios/urgencias",
    },
    "instalaciones_electricas": {
        "nombre": "Instalaciones Eléctricas, Reformas y Boletines",
        "boton": "Ver servicio: Instalaciones y Reformas Eléctricas",
        "url": "https://www.electricistavalencia.com/servicios/instalaciones-electricas",
    },
    "reparaciones_averias": {
        "nombre": "Reparaciones y Averías Eléctricas",
        "boton": "Ver servicio: Reparaciones y Averías Eléctricas",
        "url": "https://www.electricistavalencia.com/servicios/reparaciones-y-averias-electricas",
    },
    "aumento_potencia": {
        "nombre": "Aumento de Potencia y Boletín Eléctrico",
        "boton": "Ver servicio: Aumentos de Potencia",
        "url": "https://www.electricistavalencia.com/servicios/aumentos-de-potencia",
    },
    "respaldo_servicios": {
        "nombre": "Catálogo Completo de Servicios Eléctricos",
        "boton": "Ver todos nuestros servicios eléctricos",
        "url": "https://www.electricistavalencia.com/servicios",
    },
}


# ==============================================================================
# TABLA DE REGLAS DE CLASIFICACIÓN INTELIGENTE POR PALABRAS CLAVE
# (Analiza Titular + Descripción RSS · Ordenada de más específica a más general)
# Si ninguna regla específica coincide, aplica la Regla de Respaldo -> /servicios
# ==============================================================================

KEYWORD_ROUTING_RULES: List[Dict[str, Any]] = [
    # 1. Electrodomésticos de cocina y climatización específicos
    {
        "service_key": "cambiar_vitroceramica",
        "category_key": "incendio",
        "category_label": "Seguridad en la Cocina",
        "keywords": [
            "vitrocerámica", "vitroceramica", "placa de inducción", "placa de induccion",
            "inducción", "induccion", "fuegos de la cocina", "cocina eléctrica",
        ],
    },
    {
        "service_key": "cambiar_horno",
        "category_key": "incendio",
        "category_label": "Electrodomésticos y Cocina",
        "keywords": [
            "horno eléctrico", "horno electrico", "horno", "microondas",
            "electrodoméstico de cocina", "electrodomestico de cocina",
        ],
    },
    {
        "service_key": "cambiar_extractor",
        "category_key": "incendio",
        "category_label": "Seguridad en la Cocina",
        "keywords": [
            "extractor", "campana extractora", "campana de la cocina",
            "extracción de humos", "extraccion de humos", "conducto de extracción",
        ],
    },
    {
        "service_key": "aire_acondicionado",
        "category_key": "automatismos",
        "category_label": "Climatización y Ahorro",
        "keywords": [
            "aire acondicionado", "climatización", "climatizacion", "split",
            "bomba de calor", "climatizador", "refrigeración", "ola de calor",
        ],
    },
    {
        "service_key": "cambiar_ventilador",
        "category_key": "led",
        "category_label": "Confort y Ahorro en Casa",
        "keywords": [
            "ventilador de techo", "ventilador", "ventiladores",
        ],
    },
    # 2. Mecanismos específicos: timbres, enchufes e interruptores
    {
        "service_key": "reparar_timbre",
        "category_key": "automatismos",
        "category_label": "Mecanismos y Avisadores",
        "keywords": [
            "timbre", "portero automático", "portero automatico", "telefonillo",
            "videoportero", "zumbador",
        ],
    },
    {
        "service_key": "cambiar_enchufe",
        "category_key": "cortocircuito",
        "category_label": "Enchufes y Mecanismos",
        "keywords": [
            "enchufe", "enchufes", "regleta", "regletas", "toma de corriente",
            "tomas de corriente", "ladron", "ladrón eléctrico", "cargador",
            "sobrecarga en enchufe", "chispazo", "falso contacto",
        ],
    },
    {
        "service_key": "cambiar_interruptor",
        "category_key": "cortocircuito",
        "category_label": "Interruptores y Mecanismos",
        "keywords": [
            "interruptor", "interruptores", "conmutador", "pulsador",
            "mecanismo eléctrico", "mecanismos eléctricos", "apagador",
            "domótica", "domotica", "interruptor inteligente", "temporizador",
        ],
    },
    # 3. Iluminación: Lámparas decorativas vs Iluminación LED / Ahorro / Emergencia
    {
        "service_key": "cambiar_lampara",
        "category_key": "led",
        "category_label": "Lámparas e Iluminación",
        "keywords": [
            "lámpara", "lampara", "lámparas", "lamparas", "plafón", "plafon",
            "aplique", "colgante", "punto de luz", "puntos de luz", "foco led",
            "focos led", "foco de luz",
        ],
    },
    {
        "service_key": "luz_led",
        "category_key": "led",
        "category_label": "Iluminación LED y Ahorro",
        "keywords": [
            "led", "iluminación", "iluminacion", "alumbrado", "luminaria",
            "luminarias", "ahorro lumínico", "ahorro luminico", "luz de emergencia",
            "luces de emergencia", "alumbrado de emergencia", "tubo fluorescente",
            "tira led", "bombilla", "bombillas", "eficiencia lumínica",
        ],
    },
    # 4. Aumentos de potencia, sobrecargas, consumo y boletines
    {
        "service_key": "aumento_potencia",
        "category_key": "automatismos",
        "category_label": "Potencia y Boletines",
        "keywords": [
            "aumento de potencia", "aumentar potencia", "potencia contratada",
            "sobrecarga", "exceso de consumo", "pico de consumo", "factura de la luz",
            "ahorro energético", "ahorro energetico", "eficiencia energética",
            "boletín eléctrico", "boletin electrico", "certificado eléctrico",
            "certificado cie", "boletín cie", "alta de luz", "alta nueva", "término de potencia",
        ],
    },
    # 5. Cuadro eléctrico, diferenciales, magnetotérmicos y automatismos
    {
        "service_key": "cuadro_electrico",
        "category_key": "automatismos",
        "category_label": "Cuadros y Automatismos",
        "keywords": [
            "cuadro eléctrico", "cuadro electrico", "cuadro de luces", "cuadro general",
            "interruptor diferencial", "salta el diferencial", "fallo diferencial",
            "magnetotérmico", "magnetotermico", "interruptor automático",
            "automatismo", "automatismos", "fusible", "fusibles",
            "protector de sobretensión", "sobretensiones", "subida de tensión",
            "salta la luz", "separar circuitos",
        ],
    },
    # 6. Urgencias eléctricas y apagones repentinos/masivos
    {
        "service_key": "urgencias",
        "category_key": "apagon",
        "category_label": "Urgencias y Suministro",
        "keywords": [
            "urgencia", "urgente", "emergencia eléctrica", "sin luz", "apagón",
            "apagon", "corte de luz", "cortes de luz", "corte de suministro",
            "sin suministro", "deja sin electricidad", "deja sin luz", "madrugada",
            "horas sin luz", "incidencia en el suministro",
        ],
    },
    # 7. Instalaciones eléctricas completas, cableado, reformas y rehabilitación
    {
        "service_key": "instalaciones_electricas",
        "category_key": "incendio",
        "category_label": "Instalaciones y Reformas",
        "keywords": [
            "instalación eléctrica", "instalacion electrica", "instalaciones eléctricas",
            "reforma eléctrica", "reforma electrica", "cableado", "cables antiguos",
            "acometida", "línea nueva", "linea nueva", "rehabilitación", "rehabilitacion",
            "obra nueva", "vivienda antigua", "edificio antiguo", "incendio eléctrico",
            "incendio electrico", "incendio en el sótano", "incendio en una vivienda",
            "incendio en una casa", "incendio en un edificio",
        ],
    },
    # 8. Reparaciones, averías y cortocircuitos
    {
        "service_key": "reparaciones_averias",
        "category_key": "averia",
        "category_label": "Reparaciones y Averías",
        "keywords": [
            "avería eléctrica", "averia electrica", "avería", "averia",
            "cortocircuito", "fallo eléctrico", "fallo electrico", "reparación eléctrica",
            "reparacion electrica", "derivación", "derivacion", "toma de tierra",
            "mal funcionamiento", "mantenimiento eléctrico", "falta de mantenimiento",
        ],
    },
]


# ==============================================================================
# CONFIGURACIÓN DE BÚSQUEDAS Y TEMÁTICAS (Google News RSS en Español - España)
# ==============================================================================

SEARCH_QUERIES: List[Tuple[str, str]] = [
    # Iluminación LED, lámparas y ahorro lumínico
    ('"iluminación LED" Valencia', "Iluminación LED y Ahorro"),
    ('alumbrado LED ahorro energético Valencia', "Iluminación LED y Ahorro"),
    # Automatismos, domótica, potencia y cuadros eléctricos
    ('domótica ahorro energético vivienda Valencia', "Automatismos y Domótica"),
    ('"cuadro eléctrico" OR diferencial Valencia', "Cuadros y Automatismos"),
    ('ahorro factura luz potencia eléctrica Valencia', "Potencia y Boletines"),
    # Electrodomésticos, enchufes, climatización y reformas
    ('aire acondicionado consumo eléctrico Valencia', "Climatización y Ahorro"),
    ('incendio cocina horno OR vitrocerámica OR enchufe Valencia', "Seguridad en el Hogar"),
    # Prevención, mantenimiento y suministro en Valencia
    ('"incendio eléctrico" Valencia', "Instalaciones y Reformas"),
    ('cortocircuito incendio eléctrico Valencia', "Reparaciones y Averías"),
    ('"apagón" OR "cortes de luz" Valencia', "Urgencias y Suministro"),
    ('"avería eléctrica" Valencia', "Reparaciones y Averías"),
    ('"instalación eléctrica" Comunidad Valenciana', "Instalaciones y Reformas"),
]

GOOGLE_NEWS_RSS_BASE = "https://news.google.com/rss/search?q={query}&hl=es&gl=ES&ceid=ES:es"
MAX_NEWS_ITEMS = 18
USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/124.0.0.0 Safari/537.36"
)

MESES_ES = {
    1: "enero",
    2: "febrero",
    3: "marzo",
    4: "abril",
    5: "mayo",
    6: "junio",
    7: "julio",
    8: "agosto",
    9: "septiembre",
    10: "octubre",
    11: "noviembre",
    12: "diciembre",
}

MESES_CORTOS_ES = {
    1: "ene",
    2: "feb",
    3: "mar",
    4: "abr",
    5: "may",
    6: "jun",
    7: "jul",
    8: "ago",
    9: "sep",
    10: "oct",
    11: "nov",
    12: "dic",
}


# ==============================================================================
# PLANTILLAS AMIGABLES Y CERCANAS ("CONSEJO PRÁCTICO DEL INSTALADOR")
# ==============================================================================

TEMPLATES_BY_SERVICE: Dict[str, List[str]] = {
    "cambiar_enchufe": [
        "💡 Mantener los enchufes firmes en la pared y evitar conectar varios aparatos potentes en una misma regleta es la forma más sencilla de ganar en comodidad y seguridad diaria.",
        "💡 Si notas que algún enchufe de casa baila, está envejecido o se templa al usarlo, renovarlo por un mecanismo moderno es un trabajo limpio y muy rápido.",
    ],
    "cambiar_interruptor": [
        "💡 Actualizar los interruptores antiguos o incorporar mecanismos modernos y temporizadores aporta mucha comodidad en el día a día y mejora la estética de tu hogar.",
        "💡 Unos interruptores suaves y bien ajustados evitan falsos contactos y permiten controlar la iluminación de cada habitación con total fiabilidad.",
    ],
    "cambiar_lampara": [
        "💡 Renovar las lámparas o puntos de luz del salón, dormitorios o comedor transforma por completo el ambiente de casa y hace que la lectura o el descanso sean mucho más agradables.",
        "💡 Instalar una lámpara o plafón nuevo con conexiones bien aisladas y sujetas al techo te garantiza una iluminación bonita, segura y duradera.",
    ],
    "luz_led": [
        "💡 Pasarse a una iluminación LED moderna en la cocina, el hogar o el comercio ofrece una luz mucho más clara y confortable para la vista, ahorrando desde el primer recibo.",
        "💡 Además del ahorro diario de las luces LED, contar con una luz de emergencia bien situada aporta muchísima tranquilidad ante cualquier corte de suministro.",
    ],
    "cambiar_ventilador": [
        "💡 Un ventilador de techo bien equilibrado y conectado a tu punto de luz refresca tu hogar de forma silenciosa y con un consumo eléctrico mínimo.",
        "💡 Instalar un ventilador de techo moderno con luz LED integrada es una solución práctica, cómoda y muy económica para disfrutar del salón o el dormitorio.",
    ],
    "cambiar_horno": [
        "💡 Los hornos eléctricos necesitan una toma de corriente adecuada y una línea bien protegida en el cuadro para funcionar a pleno rendimiento con total tranquilidad.",
        "💡 Al instalar o renovar tu horno en la cocina, dejar su conexión eléctrica revisada por un profesional evita que salte la luz cuando estás cocinando.",
    ],
    "cambiar_vitroceramica": [
        "💡 Las placas vitrocerámicas y de inducción trabajan con mucha potencia; conectarlas con su cableado y enchufe específico de fuerza garantiza un uso seguro durante años.",
        "💡 Si vas a cambiar tu vitrocerámica o notas que salta el automático al encender varios fuegos, revisamos su línea eléctrica en pocos minutos para tu total comodidad.",
    ],
    "cambiar_extractor": [
        "💡 Una campana extractora bien instalada y con su toma eléctrica protegida de la grasa y el vapor mantiene tu cocina limpia, bien iluminada y segura.",
        "💡 Renovar el extractor de la cocina con una conexión eléctrica limpia y ordenada reduce ruidos y evita averías por humedad o calor.",
    ],
    "aire_acondicionado": [
        "💡 Para disfrutar del aire acondicionado sin que salte el cuadro de luces, es muy recomendable que el equipo cuente con su propio circuito independiente y protegido.",
        "💡 Una instalación de climatización bien dimensionada refresca o calienta tu vivienda gastando menos energía y cuidando el resto de tus electrodomésticos.",
    ],
    "reparar_timbre": [
        "💡 Que el timbre o avisador de casa funcione siempre a la primera es un pequeño detalle que da mucha comodidad a diario, especialmente en viviendas amplias.",
        "💡 Si tu timbre suena flojo o se queda enganchado, sustituir el pulsador o el zumbador es una reparación rápida, limpia y muy económica.",
    ],
    "cuadro_electrico": [
        "💡 Tener el cuadro de luces puesto al día, con los circuitos bien separados y protecciones modernas, cuida todos tus electrodomésticos de forma silenciosa y automática.",
        "💡 En una sola mañana podemos actualizar tu cuadro eléctrico general para que sea más seguro, fácil de entender y esté preparado para tus necesidades actuales.",
    ],
    "aumento_potencia": [
        "💡 Con los años añadimos nuevos equipos en casa; ajustar la potencia o poner al día el boletín eléctrico te permite encender varios electrodomésticos a la vez sin que salte la luz.",
        "💡 Revisar el reparto de consumo en tu instalación ayuda a aprovechar mejor la energía contratada y a ahorrar en la factura de la luz con tranquilidad.",
    ],
    "urgencias": [
        "💡 Ante un corte imprevisto de luz en casa o en tu negocio, contar con un instalador cercano en Valencia que acuda rápido te devuelve la normalidad sin complicaciones.",
        "💡 Cuando se va la luz en el barrio o salta el interruptor general, un cuadro bien protegido evita que la vuelta de la corriente dañe tu nevera o televisor.",
    ],
    "instalaciones_electricas": [
        "💡 Si tu vivienda o local tiene más de 20 años, revisar o poner al día la instalación eléctrica es la mejor inversión en confort, ahorro y tranquilidad para toda la familia.",
        "💡 Una instalación eléctrica moderna y certificada revaloriza tu vivienda y te permite disfrutar de todos tus aparatos con total confianza.",
    ],
    "reparaciones_averias": [
        "💡 Si notas que alguna luz parpadea o que un interruptor del cuadro baja de vez en cuando, revisarlo a tiempo con un instalador de confianza lo soluciona de forma sencilla y definitiva.",
        "💡 Igual que revisamos el coche o la caldera, un vistazo preventivo a las conexiones eléctricas evita averías inoportunas y mantiene todo funcionando como el primer día.",
    ],
    "respaldo_servicios": [
        "💡 Contar con un electricista autorizado de confianza en Valencia te permite resolver cualquier consulta, mejora o revisión en tu hogar con trato cercano y presupuesto claro.",
        "💡 Cuidar la electricidad de casa con pequeñas mejoras preventivas es la forma más cómoda y económica de disfrutar de tu hogar con total tranquilidad.",
    ],
}

FRIENDLY_TIPS_BY_SERVICE: Dict[str, str] = {
    "cambiar_enchufe": "Consejo útil: Conecta los aparatos de mayor potencia directamente al enchufe de la pared en lugar de usar regletas múltiples.",
    "cambiar_interruptor": "Consejo útil: Los mecanismos modernos e interruptores temporizados ayudan a no dejar luces encendidas por descuido.",
    "cambiar_lampara": "Consejo útil: Antes de manipular una lámpara en casa, baja siempre el interruptor general del cuadro de luces.",
    "luz_led": "Consejo útil: La iluminación LED de tono cálido o neutro descansa mejor la vista y consume hasta un 80 % menos.",
    "cambiar_ventilador": "Consejo útil: Un ventilador de techo con motor eficiente refresca la estancia consumiendo menos que una bombilla tradicional.",
    "cambiar_horno": "Consejo útil: Asegúrate de que el enchufe del horno sea accesible y tenga su propio interruptor identificado en el cuadro.",
    "cambiar_vitroceramica": "Consejo útil: La vitrocerámica debe ir conectada a una toma de fuerza de 25A con cableado de sección adecuada.",
    "cambiar_extractor": "Consejo útil: Mantener limpios los filtros de la campana reduce el esfuerzo del motor eléctrico y alarga su vida útil.",
    "aire_acondicionado": "Consejo útil: Una temperatura suave de 24-25 ºC en verano mantiene el hogar fresco sin sobrecargar la línea eléctrica.",
    "reparar_timbre": "Consejo útil: Podemos instalar timbres con sonido agradable y volumen regulable para que se escuchen bien en toda la casa.",
    "cuadro_electrico": "Consejo útil: Pulsa una vez al mes el botón 'T' (Test) de tu diferencial para comprobar que el sistema de seguridad está activo.",
    "aumento_potencia": "Consejo útil: Si te salta el automático al poner el horno y la lavadora a la vez, te asesoramos sobre si conviene separar circuitos o ampliar potencia.",
    "urgencias": "Consejo útil: Si se va la luz solo en tu vivienda, prueba a bajar todos los automáticos del cuadro y subirlos uno a uno despacio.",
    "instalaciones_electricas": "Consejo útil: Etiquetar cada interruptor del cuadro de luces (Cocina, Salón, Enchufes, Clima) facilita muchísimo el uso diario.",
    "reparaciones_averias": "Consejo útil: Nunca fuerces un interruptor del cuadro que vuelve a bajar solo; llámanos y localizamos el motivo con total seguridad.",
    "respaldo_servicios": "Consejo útil: Una revisión visual preventiva de tu cuadro y enchufes principales te aporta tranquilidad para muchos años.",
}


# ==============================================================================
# MOTOR DE CLASIFICACIÓN INTELIGENTE (TITULAR + DESCRIPCIÓN -> SERVICIO REAL)
# ==============================================================================

def strip_html_tags(raw_html: str) -> str:
    """Limpia etiquetas HTML de la descripción RSS para analizar el texto limpio."""
    if not raw_html:
        return ""
    unescaped = html.unescape(raw_html)
    clean = re.sub(r"<[^>]+>", " ", unescaped)
    clean = re.sub(r"\s+", " ", clean).strip()
    return clean


def classify_news_to_service(title: str, description: str) -> Tuple[str, str, str, Dict[str, str], str]:
    """
    Analiza el titular y la descripción de la noticia buscando coincidencias
    con las palabras clave de cada servicio real.
    - Da mayor peso a las palabras clave que aparecen en el titular (peso x3)
      frente a las que aparecen en la descripción (peso x1), y prioriza las reglas
      más específicas (definidas primero en KEYWORD_ROUTING_RULES).
    - Si no encuentra ninguna coincidencia específica, aplica la Regla de Respaldo
      enlazando a https://www.electricistavalencia.com/servicios.

    Retorna: (service_key, category_key, category_label, service_info, matched_keyword)
    """
    t_low = (title or "").lower()
    d_low = (description or "").lower()

    best_rule: Optional[Dict[str, Any]] = None
    best_score = 0
    best_kw = ""

    for idx, rule in enumerate(KEYWORD_ROUTING_RULES):
        rule_score = 0
        matched_kw = ""
        # Bonus de especificidad por orden en la tabla
        specificity_bonus = len(KEYWORD_ROUTING_RULES) - idx

        for kw in rule["keywords"]:
            kw_low = kw.lower()
            if kw_low in t_low:
                rule_score += 30 + len(kw_low)
                if not matched_kw:
                    matched_kw = kw
            elif kw_low in d_low:
                rule_score += 10 + len(kw_low)
                if not matched_kw:
                    matched_kw = kw

        if rule_score > 0:
            total_score = rule_score * 100 + specificity_bonus
            if total_score > best_score:
                best_score = total_score
                best_rule = rule
                best_kw = matched_kw

    if best_rule is not None:
        s_key = best_rule["service_key"]
        return (
            s_key,
            best_rule["category_key"],
            best_rule["category_label"],
            SERVICIOS_WEB[s_key],
            best_kw,
        )

    # REGLA DE RESPALDO: tema eléctrico general -> https://www.electricistavalencia.com/servicios
    return (
        "respaldo_servicios",
        "general",
        "Servicios Eléctricos",
        SERVICIOS_WEB["respaldo_servicios"],
        "tema eléctrico general (respaldo)",
    )


def generate_ai_advice(title: str, description: str, source: str, service_name: str) -> Optional[str]:
    """
    Si existe OPENAI_API_KEY o GEMINI_API_KEY / GOOGLE_API_KEY en el entorno,
    solicita a la IA un 'Consejo práctico del instalador' de 2 frases con tono amable,
    cercano y fácil de entender para personas mayores de 45 años.
    """
    openai_key = os.environ.get("OPENAI_API_KEY", "").strip()
    gemini_key = (
        os.environ.get("GEMINI_API_KEY", "").strip()
        or os.environ.get("GOOGLE_API_KEY", "").strip()
    )

    prompt = (
        "Eres un instalador electricista autorizado, cercano y de confianza de ElectricistaValencia.Com. "
        "A partir de la siguiente noticia en Valencia/Comunidad Valenciana:\n"
        f"Titular: \"{title}\"\n"
        f"Resumen: \"{description[:220]}\"\n"
        f"Servicio relacionado que ofrecemos: {service_name}\n\n"
        "Redacta un 'Consejo práctico del instalador' breve (2 frases, unas 35-45 palabras) "
        "que empiece por '💡'. "
        "Usa un tono amigable, cercano, positivo y tranquilizador, pensado para clientes mayores de 45 años. "
        "Evita cualquier tono alarmista o amarillista y no uses tecnicismos complicados."
    )

    ssl_ctx = ssl.create_default_context()

    if openai_key:
        try:
            url = "https://api.openai.com/v1/chat/completions"
            payload = {
                "model": os.environ.get("OPENAI_MODEL", "gpt-4o-mini"),
                "messages": [
                    {"role": "system", "content": "Responde únicamente con el consejo práctico en español, con tono amable y tranquilizador."},
                    {"role": "user", "content": prompt},
                ],
                "temperature": 0.6,
                "max_tokens": 140,
            }
            req = urllib.request.Request(
                url,
                data=json.dumps(payload).encode("utf-8"),
                headers={
                    "Content-Type": "application/json",
                    "Authorization": f"Bearer {openai_key}",
                },
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=10, context=ssl_ctx) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                text = data["choices"][0]["message"]["content"].strip()
                if text:
                    if not text.startswith("💡"):
                        text = "💡 " + text
                    return text
        except Exception as exc:
            print(f"[INFO] OpenAI API no disponible ({exc}). Usando plantillas por servicio.", file=sys.stderr)

    if gemini_key:
        try:
            model = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash")
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={gemini_key}"
            payload = {
                "contents": [{"parts": [{"text": prompt}]}],
                "generationConfig": {"temperature": 0.6, "maxOutputTokens": 150},
            }
            req = urllib.request.Request(
                url,
                data=json.dumps(payload).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=10, context=ssl_ctx) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                candidates = data.get("candidates", [])
                if candidates:
                    parts = candidates[0].get("content", {}).get("parts", [])
                    if parts and "text" in parts[0]:
                        text = parts[0]["text"].strip()
                        if text:
                            if not text.startswith("💡"):
                                text = "💡 " + text
                            return text
        except Exception as exc:
            print(f"[INFO] Gemini API no disponible ({exc}). Usando plantillas por servicio.", file=sys.stderr)

    return None


def generate_template_advice(title: str, service_key: str) -> str:
    """
    Genera un 'Consejo práctico del instalador' específico para el servicio asignado,
    con un tono amable, positivo y claro.
    """
    templates = TEMPLATES_BY_SERVICE.get(service_key, TEMPLATES_BY_SERVICE["respaldo_servicios"])
    digest = int(hashlib.md5(title.encode("utf-8")).hexdigest(), 16)
    return templates[digest % len(templates)]


# ==============================================================================
# DESCARGA Y PROCESAMIENTO DE GOOGLE NEWS RSS
# ==============================================================================

def clean_title_and_source(raw_title: str, source_tag_text: Optional[str]) -> Tuple[str, str]:
    """Separa el titular limpio y el nombre del medio de comunicación."""
    title = html.unescape(raw_title or "").strip()
    source = html.unescape(source_tag_text or "").strip()

    if " - " in title:
        parts = title.rsplit(" - ", 1)
        candidate_title, candidate_source = parts[0].strip(), parts[1].strip()
        if not source:
            source = candidate_source
        if candidate_title:
            title = candidate_title

    if not source:
        source = "Prensa Valencia"

    return title, source


def normalize_title_for_dedup(title: str) -> str:
    """Normaliza un titular para evitar noticias duplicadas entre distintas búsquedas."""
    cleaned = re.sub(r"[^a-záéíóúñü0-9\s]", "", title.lower())
    words = [w for w in cleaned.split() if len(w) > 3]
    return " ".join(words[:10])


def parse_rss_date(pub_date_str: str) -> datetime.datetime:
    """Convierte la fecha RFC 2822 de RSS a datetime con zona horaria UTC."""
    if not pub_date_str:
        return datetime.datetime.now(datetime.timezone.utc)
    try:
        dt = email.utils.parsedate_to_datetime(pub_date_str)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=datetime.timezone.utc)
        return dt.astimezone(datetime.timezone.utc)
    except Exception:
        return datetime.datetime.now(datetime.timezone.utc)


def format_date_es(dt: datetime.datetime) -> Tuple[str, str]:
    """Retorna (fecha_larga, fecha_corta) en español."""
    local_dt = dt.astimezone(datetime.timezone(datetime.timedelta(hours=1)))
    day = local_dt.day
    month_long = MESES_ES.get(local_dt.month, "")
    month_short = MESES_CORTOS_ES.get(local_dt.month, "")
    year = local_dt.year
    return (f"{day} de {month_long} de {year}", f"{day} {month_short} {year}")


def is_relevant_electrical_news(title: str, description: str, source: str = "") -> bool:
    """
    Filtra resultados irrelevantes (deportes, política o noticias de otros países)
    para conservar únicamente noticias reales sobre electricidad, iluminación,
    electrodomésticos, climatización, automatismos y suministro en España.
    """
    t = (title or "").lower()
    d = (description or "").lower()
    s = (source or "").lower()
    combined = f"{t} {d}"

    venezuela_markers = [
        "carabobo",
        "carabobeño",
        "carabobeno",
        "notitarde",
        "los guayos",
        "naguanagua",
        "corpoelec",
        "trigal sur",
        "tocuyito",
        "el nacional",
        "venezuela",
        "bolívar",
        "maduro",
    ]
    if any(v in combined or v in s for v in venezuela_markers):
        return False

    blacklist = [
        "valencia cf",
        "mestalla",
        "corberán",
        "baraja",
        "laliga",
        "copa del rey",
        "fichaje",
        "delantero",
        "entrenador",
        "valencia basket",
        "roig arena",
        "levante ud",
        "goleada",
        "penalti",
        "teatral",
        "boca",
        "talleres",
        "bolavip",
        "silla vacía",
        "silla vacia",
        "abelardo",
        "asesin",
        "cuchillada",
        "homicidio",
        "delirante",
        "coche eléctrico",
        "coches eléctricos",
        "vehículo eléctrico",
        "volkswagen",
    ]
    if any(b in combined or b in s for b in blacklist):
        return False

    electrical_keywords = [
        "incendio",
        "eléctric",
        "electric",
        "cortocircuito",
        "apagón",
        "apagon",
        "avería",
        "averia",
        "corte de luz",
        "cortes de luz",
        "factura de la luz",
        "sin luz",
        "led",
        "iluminación",
        "iluminacion",
        "alumbrado",
        "luminaria",
        "lámpara",
        "lampara",
        "domótica",
        "domotica",
        "automatismo",
        "suministro",
        "cuadro",
        "interruptor diferencial",
        "enchufe",
        "interruptor",
        "horno",
        "vitrocerámica",
        "vitroceramica",
        "aire acondicionado",
        "climatiza",
        "ventilador",
        "extractor",
        "timbre",
        "cable",
        "transformador",
        "sobrecarga",
        "potencia eléctrica",
        "aumento de potencia",
        "boletín",
        "boletin",
        "energétic",
        "energetic",
        "instalación",
        "instalacion",
        "sobretensión",
        "alta tensión",
        "baja tensión",
    ]
    return any(k in t for k in electrical_keywords)


def fetch_news_from_google_rss() -> List[Dict[str, str]]:
    """
    Consulta los términos en Google News RSS, descarga y analiza titular + descripción,
    clasifica cada noticia en su servicio específico (o /servicios por respaldo)
    y selecciona una muestra variada y reciente.
    """
    ssl_ctx = ssl.create_default_context()
    collected: List[Dict] = []
    seen_keys = set()

    ai_available = bool(
        os.environ.get("OPENAI_API_KEY", "").strip()
        or os.environ.get("GEMINI_API_KEY", "").strip()
        or os.environ.get("GOOGLE_API_KEY", "").strip()
    )
    if ai_available:
        print("[INFO] API de IA detectada en el entorno: se redactarán consejos prácticos con IA.")
    else:
        print("[INFO] No se detectó API de IA en el entorno: usando plantillas dinámicas por servicio.")

    for idx_q, (query_str, _query_label) in enumerate(SEARCH_QUERIES):
        if idx_q > 0:
            time.sleep(1.0)
        encoded_q = urllib.parse.quote(query_str)
        url = GOOGLE_NEWS_RSS_BASE.format(query=encoded_q)
        print(f"[RSS] Buscando: {query_str} ...")

        xml_bytes = None
        for attempt in range(2):
            try:
                req = urllib.request.Request(
                    url,
                    headers={
                        "User-Agent": USER_AGENT,
                        "Accept": "application/rss+xml, application/xml, text/xml;q=0.9, */*;q=0.8",
                        "Accept-Language": "es-ES,es;q=0.9",
                    },
                )
                with urllib.request.urlopen(req, timeout=15, context=ssl_ctx) as response:
                    xml_bytes = response.read()
                break
            except Exception as exc:
                if attempt == 0 and "429" in str(exc):
                    time.sleep(2.5)
                    continue
                print(f"[WARN] No se pudo descargar el feed para '{query_str}': {exc}", file=sys.stderr)
        if not xml_bytes:
            continue

        try:
            root = ET.fromstring(xml_bytes)
        except ET.ParseError as exc:
            print(f"[WARN] Error al parsear XML para '{query_str}': {exc}", file=sys.stderr)
            continue

        items = root.findall(".//item")
        for item in items:
            raw_title = item.findtext("title") or ""
            raw_desc = item.findtext("description") or ""
            pub_date_raw = item.findtext("pubDate") or ""
            source_elem = item.find("source")
            source_text = source_elem.text if source_elem is not None else ""

            if not raw_title:
                continue

            title, source = clean_title_and_source(raw_title, source_text)
            clean_desc = strip_html_tags(raw_desc)
            # Evitar que la descripción sea solo una repetición idéntica del nombre del medio
            if source and clean_desc.endswith(source):
                clean_desc = clean_desc[: -len(source)].strip()

            if not is_relevant_electrical_news(title, clean_desc, source):
                continue

            dedup_key = normalize_title_for_dedup(title)
            if not dedup_key or dedup_key in seen_keys:
                continue

            seen_keys.add(dedup_key)

            dt = parse_rss_date(pub_date_raw)
            date_long, date_short = format_date_es(dt)
            service_key, cat_key, cat_label, service_info, matched_kw = classify_news_to_service(
                title, clean_desc
            )

            collected.append(
                {
                    "title": title,
                    "description": clean_desc,
                    "source": source,
                    "dt": dt,
                    "date_long": date_long,
                    "date_short": date_short,
                    "date_iso": dt.strftime("%Y-%m-%d"),
                    "service_key": service_key,
                    "category_key": cat_key,
                    "category_label": cat_label,
                    "service_name": service_info["nombre"],
                    "service_btn": service_info["boton"],
                    "service_url": service_info["url"],
                    "matched_kw": matched_kw,
                }
            )

    collected.sort(key=lambda x: x["dt"], reverse=True)

    # Garantizar máxima diversidad de servicios en las 18 noticias mostradas:
    # Primero tomamos hasta 2 noticias de cada servicio distinto que haya aparecido,
    # y luego completamos hasta MAX_NEWS_ITEMS por orden cronológico.
    by_service: Dict[str, List[Dict]] = {}
    for item in collected:
        by_service.setdefault(item["service_key"], []).append(item)

    selected: List[Dict] = []
    selected_titles = set()

    for round_idx in range(2):
        for s_key, s_items in by_service.items():
            if round_idx < len(s_items) and len(selected) < MAX_NEWS_ITEMS:
                candidate = s_items[round_idx]
                if candidate["title"] not in selected_titles:
                    selected.append(candidate)
                    selected_titles.add(candidate["title"])

    for item in collected:
        if len(selected) >= MAX_NEWS_ITEMS:
            break
        if item["title"] not in selected_titles:
            selected.append(item)
            selected_titles.add(item["title"])

    selected.sort(key=lambda x: x["dt"], reverse=True)

    for idx, item in enumerate(selected, start=1):
        ai_comment = (
            generate_ai_advice(item["title"], item["description"], item["source"], item["service_name"])
            if ai_available
            else None
        )
        if ai_comment:
            item["advice_comment"] = ai_comment
        else:
            item["advice_comment"] = generate_template_advice(item["title"], item["service_key"])

        item["friendly_tip"] = FRIENDLY_TIPS_BY_SERVICE.get(
            item["service_key"], FRIENDLY_TIPS_BY_SERVICE["respaldo_servicios"]
        )
        item["id"] = f"noticia-{idx:02d}"
        print(
            f"  [{idx:02d}] '{item['title'][:58]}...' -> {item['service_url']} (clave: '{item['matched_kw']}')"
        )

    print(f"[OK] Total de noticias reales procesadas y enrutadas a servicios: {len(selected)}")
    return selected


# ==============================================================================
# GENERACIÓN DEL ARCHIVO INDEX.HTML (ESTILO GOOGLE CLARO · ENLACES COMPATIBLES CON SANDBOX)
# ==============================================================================

def build_html(news_list: List[Dict[str, str]]) -> str:
    """
    Construye index.html con diseño claro estilo Google (Light Mode),
    sin enlaces externos a periódicos y con todos los botones apuntando a los
    servicios específicos de ElectricistaValencia.Com con target="_blank" rel="noopener noreferrer".
    """
    now_es = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=1)))
    day_now = now_es.day
    month_now = MESES_ES.get(now_es.month, "")
    year_now = now_es.year
    updated_str = f"{day_now} de {month_now} de {year_now}"

    total_news = len(news_list)

    cards_html_parts: List[str] = []

    for item in news_list:
        title_esc = html.escape(item["title"])
        source_esc = html.escape(item["source"])
        date_short_esc = html.escape(item["date_short"])
        date_long_esc = html.escape(item["date_long"])
        cat_label_esc = html.escape(item["category_label"])
        cat_key_esc = html.escape(item["category_key"])
        advice_esc = html.escape(item["advice_comment"])
        friendly_tip_esc = html.escape(item["friendly_tip"])
        service_url_esc = html.escape(item["service_url"])
        service_btn_esc = html.escape(item["service_btn"])
        service_name_esc = html.escape(item["service_name"])

        card_html = f"""
        <article class="news-card" data-category="{cat_key_esc}">
            <div class="card-body">
                <div class="card-meta">
                    <span class="category-chip">{cat_label_esc}</span>
                    <span class="news-source-plain" title="Publicado el {date_long_esc}">
                        Fuente: {source_esc} · <time datetime="{item['date_iso']}">{date_short_esc}</time>
                    </span>
                </div>

                <h2 class="news-title">
                    {title_esc}
                </h2>

                <div class="installer-advice" role="note" aria-label="Consejo práctico del instalador">
                    <div class="advice-header">
                        <span class="advice-badge">Consejo práctico del instalador</span>
                    </div>
                    <p class="advice-text">{advice_esc}</p>
                    <p class="advice-extra">{friendly_tip_esc}</p>
                </div>
            </div>

            <div class="card-footer">
                <div class="service-match-label">
                    Servicio recomendado: <strong>{service_name_esc}</strong>
                </div>
                <a href="{service_url_esc}" target="_blank" rel="noopener noreferrer" class="read-more-btn">
                    <span>{service_btn_esc}</span>
                    <span class="btn-arrow" aria-hidden="true">→</span>
                </a>
            </div>
        </article>
        """
        cards_html_parts.append(card_html)

    if not cards_html_parts:
        cards_section_html = """
        <div class="empty-state">
            <h3>Estamos actualizando las noticias del día</h3>
            <p>En breve volverán a mostrarse las últimas noticias y consejos prácticos de electricidad en Valencia.</p>
        </div>
        """
    else:
        cards_section_html = "\n".join(cards_html_parts)

    html_doc = f"""<!DOCTYPE html>
<html lang="es">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Actualidad y Consejos de Electricidad en Valencia | ElectricistaValencia.Com</title>
    <meta name="description" content="Noticias actuales sobre iluminación LED, ahorro energético, cuadros eléctricos, electrodomésticos y mantenimiento en Valencia, con consejos prácticos de ElectricistaValencia.Com.">
    <meta name="robots" content="index, follow">
    <meta name="theme-color" content="#ffffff">
    <link rel="preconnect" href="https://fonts.googleapis.com">
    <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
    <link href="https://fonts.googleapis.com/css2?family=Google+Sans:wght@500;700&family=Roboto:wght@400;500;700&display=swap" rel="stylesheet">
    <style>
        :root {{
            --bg-page: #f8f9fa;
            --bg-surface: #ffffff;
            --bg-soft-blue: #e8f0fe;
            --bg-advice: #f1f7fe;
            --border-card: #dadce0;
            --border-focus: #1a73e8;
            --google-blue: #1a73e8;
            --google-blue-hover: #1557b0;
            --google-blue-dark: #174ea6;
            --text-main: #1f1f1f;
            --text-secondary: #3c4043;
            --radius-card: 16px;
            --radius-btn: 10px;
            --shadow-subtle: 0 1px 3px rgba(60, 64, 67, 0.12), 0 4px 12px rgba(60, 64, 67, 0.06);
            --shadow-hover: 0 4px 16px rgba(26, 115, 232, 0.14);
        }}

        * {{
            box-sizing: border-box;
            margin: 0;
            padding: 0;
        }}

        html {{
            font-size: 18px;
            scroll-behavior: smooth;
        }}

        body {{
            font-family: 'Roboto', -apple-system, BlinkMacSystemFont, "Segoe UI", Arial, sans-serif;
            background-color: var(--bg-page);
            color: var(--text-main);
            font-size: 1rem;
            line-height: 1.65;
            -webkit-font-smoothing: antialiased;
        }}

        /* CABECERA LIMPIA ESTILO GOOGLE SITES */
        .site-header {{
            background-color: var(--bg-surface);
            border-bottom: 1px solid var(--border-card);
            position: sticky;
            top: 0;
            z-index: 100;
        }}

        .header-inner {{
            max-width: 1200px;
            margin: 0 auto;
            padding: 1rem 1.5rem;
            display: flex;
            align-items: center;
            justify-content: space-between;
            flex-wrap: wrap;
            gap: 1rem;
        }}

        .brand-link {{
            display: inline-flex;
            align-items: center;
            gap: 0.85rem;
            text-decoration: none;
            color: var(--text-main);
        }}

        .brand-logo {{
            width: 46px;
            height: 46px;
            border-radius: 12px;
            background-color: var(--google-blue);
            color: #ffffff;
            display: flex;
            align-items: center;
            justify-content: center;
            font-size: 1.4rem;
            font-weight: 700;
        }}

        .brand-titles {{
            display: flex;
            flex-direction: column;
        }}

        .brand-name {{
            font-family: 'Google Sans', 'Roboto', sans-serif;
            font-size: 1.25rem;
            font-weight: 700;
            color: var(--text-main);
            line-height: 1.2;
        }}

        .brand-name span {{
            color: var(--google-blue);
        }}

        .brand-tagline {{
            font-size: 0.9rem;
            color: var(--text-secondary);
        }}

        .header-right {{
            display: flex;
            align-items: center;
            gap: 0.85rem;
            flex-wrap: wrap;
        }}

        .update-pill {{
            background-color: var(--bg-page);
            border: 1px solid var(--border-card);
            color: var(--text-secondary);
            padding: 0.45rem 0.9rem;
            border-radius: 999px;
            font-size: 0.88rem;
            font-weight: 500;
        }}

        .secondary-header-btn {{
            display: inline-flex;
            align-items: center;
            justify-content: center;
            min-height: 48px;
            padding: 0.65rem 1.2rem;
            background-color: var(--bg-surface);
            color: var(--google-blue);
            border: 1px solid var(--google-blue);
            font-size: 0.96rem;
            font-weight: 700;
            border-radius: var(--radius-btn);
            text-decoration: none;
            transition: background-color 0.15s ease;
        }}

        .secondary-header-btn:hover {{
            background-color: var(--bg-soft-blue);
        }}

        .primary-header-btn {{
            display: inline-flex;
            align-items: center;
            justify-content: center;
            min-height: 48px;
            padding: 0.65rem 1.35rem;
            background-color: var(--google-blue);
            color: #ffffff;
            font-size: 0.98rem;
            font-weight: 700;
            border-radius: var(--radius-btn);
            text-decoration: none;
            transition: background-color 0.15s ease;
        }}

        .primary-header-btn:hover {{
            background-color: var(--google-blue-hover);
        }}

        /* BLOQUE DE BIENVENIDA */
        .intro-section {{
            max-width: 1200px;
            margin: 0 auto;
            padding: 2rem 1.5rem 1.25rem;
        }}

        .intro-card {{
            background-color: var(--bg-surface);
            border: 1px solid var(--border-card);
            border-radius: var(--radius-card);
            padding: 2rem 2.25rem;
            box-shadow: var(--shadow-subtle);
        }}

        .intro-badge {{
            display: inline-block;
            background-color: var(--bg-soft-blue);
            color: var(--google-blue-dark);
            font-weight: 700;
            font-size: 0.9rem;
            padding: 0.35rem 0.9rem;
            border-radius: 999px;
            margin-bottom: 1rem;
        }}

        .intro-card h1 {{
            font-family: 'Google Sans', 'Roboto', sans-serif;
            font-size: clamp(1.6rem, 2.8vw, 2.15rem);
            font-weight: 700;
            color: var(--text-main);
            line-height: 1.3;
            margin-bottom: 0.9rem;
        }}

        .intro-lead {{
            font-size: 1.08rem;
            color: var(--text-secondary);
            line-height: 1.65;
            max-width: 980px;
        }}

        /* CONTROLES DE FILTRADO Y BÚSQUEDA AMPLIOS */
        .controls-bar {{
            max-width: 1200px;
            margin: 0 auto;
            padding: 0.75rem 1.5rem 1.5rem;
            display: flex;
            align-items: center;
            justify-content: space-between;
            flex-wrap: wrap;
            gap: 1rem;
        }}

        .filter-buttons {{
            display: flex;
            align-items: center;
            gap: 0.6rem;
            flex-wrap: wrap;
        }}

        .filter-btn {{
            min-height: 48px;
            padding: 0.6rem 1.15rem;
            background-color: var(--bg-surface);
            color: var(--text-main);
            border: 1px solid var(--border-card);
            border-radius: var(--radius-btn);
            font-family: inherit;
            font-size: 0.95rem;
            font-weight: 500;
            cursor: pointer;
            transition: all 0.15s ease;
        }}

        .filter-btn:hover {{
            border-color: var(--google-blue);
            color: var(--google-blue);
        }}

        .filter-btn.active {{
            background-color: var(--google-blue);
            color: #ffffff;
            border-color: var(--google-blue);
            font-weight: 700;
        }}

        .search-box {{
            flex: 1;
            min-width: 280px;
            max-width: 360px;
        }}

        .search-input {{
            width: 100%;
            min-height: 48px;
            padding: 0.65rem 1.1rem;
            background-color: var(--bg-surface);
            border: 1px solid var(--border-card);
            border-radius: var(--radius-btn);
            font-family: inherit;
            font-size: 1rem;
            color: var(--text-main);
        }}

        .search-input:focus {{
            outline: 2px solid var(--google-blue);
            border-color: var(--google-blue);
        }}

        /* CUADRÍCULA AMPLIA: MÁXIMO 2 COLUMNAS EN ORDENADOR, 1 EN MÓVIL */
        .main-content {{
            max-width: 1200px;
            margin: 0 auto;
            padding: 0 1.5rem 3rem;
        }}

        .news-grid {{
            display: grid;
            grid-template-columns: repeat(2, 1fr);
            gap: 1.75rem;
        }}

        .news-card {{
            background-color: var(--bg-surface);
            border: 1px solid var(--border-card);
            border-radius: var(--radius-card);
            box-shadow: var(--shadow-subtle);
            display: flex;
            flex-direction: column;
            justify-content: space-between;
            transition: box-shadow 0.2s ease, border-color 0.2s ease;
        }}

        .news-card:hover {{
            border-color: var(--google-blue);
            box-shadow: var(--shadow-hover);
        }}

        .card-body {{
            padding: 1.75rem;
            display: flex;
            flex-direction: column;
            gap: 1rem;
            flex: 1;
        }}

        .card-meta {{
            display: flex;
            align-items: center;
            justify-content: space-between;
            flex-wrap: wrap;
            gap: 0.6rem;
            padding-bottom: 0.75rem;
            border-bottom: 1px solid var(--border-card);
        }}

        .category-chip {{
            display: inline-block;
            background-color: var(--bg-soft-blue);
            color: var(--google-blue-dark);
            font-size: 0.88rem;
            font-weight: 700;
            padding: 0.35rem 0.85rem;
            border-radius: 8px;
        }}

        /* FUENTE Y FECHA EN TEXTO PLANO (SIN ENLACES SALIENTES) */
        .news-source-plain {{
            font-size: 0.94rem;
            color: var(--text-secondary);
            font-weight: 500;
        }}

        /* TITULARES GRANDES Y CLAROS (22px - 24px) EN TEXTO PLANO */
        .news-title {{
            font-family: 'Google Sans', 'Roboto', sans-serif;
            font-size: 1.3rem;
            font-weight: 700;
            line-height: 1.42;
            color: var(--text-main);
        }}

        /* BLOQUE AMIGABLE: CONSEJO PRÁCTICO DEL INSTALADOR */
        .installer-advice {{
            margin-top: auto;
            background-color: var(--bg-advice);
            border: 1px solid #c2dbff;
            border-left: 5px solid var(--google-blue);
            border-radius: 12px;
            padding: 1.25rem 1.35rem;
            display: flex;
            flex-direction: column;
            gap: 0.65rem;
        }}

        .advice-header {{
            display: flex;
            align-items: center;
        }}

        .advice-badge {{
            font-family: 'Google Sans', 'Roboto', sans-serif;
            font-size: 0.95rem;
            font-weight: 700;
            color: var(--google-blue-dark);
        }}

        .advice-text {{
            font-size: 1.02rem;
            color: var(--text-main);
            line-height: 1.6;
        }}

        .advice-extra {{
            font-size: 0.94rem;
            color: var(--text-secondary);
            padding-top: 0.55rem;
            border-top: 1px solid #d2e3fc;
        }}

        .card-footer {{
            padding: 1.15rem 1.75rem 1.5rem;
            border-top: 1px solid var(--border-card);
            background-color: #fafbfc;
            border-bottom-left-radius: var(--radius-card);
            border-bottom-right-radius: var(--radius-card);
            display: flex;
            flex-direction: column;
            gap: 0.65rem;
        }}

        .service-match-label {{
            font-size: 0.9rem;
            color: var(--text-secondary);
        }}

        .service-match-label strong {{
            color: var(--text-main);
            font-weight: 700;
        }}

        /* BOTONES GRANDES Y CÓMODOS DE PULSAR QUE LLEVAN AL SERVICIO REAL */
        .read-more-btn {{
            display: flex;
            align-items: center;
            justify-content: center;
            gap: 0.6rem;
            width: 100%;
            min-height: 54px;
            padding: 0.8rem 1.25rem;
            background-color: var(--google-blue);
            color: #ffffff;
            font-size: 1.02rem;
            font-weight: 700;
            border-radius: var(--radius-btn);
            text-decoration: none;
            text-align: center;
            transition: background-color 0.15s ease;
        }}

        .read-more-btn:hover {{
            background-color: var(--google-blue-hover);
        }}

        .btn-arrow {{
            font-size: 1.2rem;
            line-height: 1;
        }}

        /* SECCIÓN DE AYUDA CERCANA AL FINAL */
        .help-section {{
            max-width: 1200px;
            margin: 0 auto 3rem;
            padding: 0 1.5rem;
        }}

        .help-box {{
            background-color: var(--bg-surface);
            border: 1px solid var(--border-card);
            border-radius: var(--radius-card);
            padding: 2rem 2.25rem;
            box-shadow: var(--shadow-subtle);
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(280px, 1fr));
            gap: 1.75rem;
        }}

        .help-item h3 {{
            font-family: 'Google Sans', 'Roboto', sans-serif;
            font-size: 1.2rem;
            color: var(--google-blue-dark);
            margin-bottom: 0.5rem;
        }}

        .help-item p {{
            font-size: 1rem;
            color: var(--text-main);
            line-height: 1.6;
        }}

        /* PIE DE PÁGINA LIMPIO CON BOTÓN DE CONTACTO DIRECTO */
        footer {{
            background-color: var(--bg-surface);
            border-top: 1px solid var(--border-card);
            padding: 2.25rem 1.5rem;
            text-align: center;
            color: var(--text-secondary);
            font-size: 0.98rem;
        }}

        .footer-inner {{
            max-width: 1200px;
            margin: 0 auto;
            display: flex;
            flex-direction: column;
            align-items: center;
            gap: 1.15rem;
        }}

        .footer-contact-btn {{
            display: inline-flex;
            align-items: center;
            justify-content: center;
            gap: 0.55rem;
            min-height: 52px;
            padding: 0.75rem 1.75rem;
            background-color: var(--google-blue);
            color: #ffffff;
            font-size: 1.02rem;
            font-weight: 700;
            border-radius: var(--radius-btn);
            text-decoration: none;
            transition: background-color 0.15s ease;
        }}

        .footer-contact-btn:hover {{
            background-color: var(--google-blue-hover);
        }}

        /* ADAPTABILIDAD A MÓVILES Y TABLETS (1 COLUMNA) */
        @media (max-width: 900px) {{
            .news-grid {{
                grid-template-columns: 1fr;
            }}
            .intro-card {{
                padding: 1.5rem;
            }}
            .card-body {{
                padding: 1.4rem;
            }}
            .card-footer {{
                padding: 1.1rem 1.4rem 1.4rem;
            }}
            .search-box {{
                max-width: 100%;
                width: 100%;
            }}
        }}
    </style>
</head>
<body>

    <header class="site-header">
        <div class="header-inner">
            <a href="{URL_INICIO}" class="brand-link" target="_blank" rel="noopener noreferrer">
                <div class="brand-logo" aria-hidden="true">⚡</div>
                <div class="brand-titles">
                    <span class="brand-name">Electricista<span>Valencia</span>.Com</span>
                    <span class="brand-tagline">Actualidad y consejos prácticos para tu hogar en Valencia</span>
                </div>
            </a>

            <div class="header-right">
                <span class="update-pill">Actualizado el {html.escape(updated_str)}</span>
                <a href="{URL_SERVICIOS}" target="_blank" rel="noopener noreferrer" class="secondary-header-btn">
                    Ver todos los servicios
                </a>
                <a href="{URL_CONTACTO}" target="_blank" rel="noopener noreferrer" class="primary-header-btn">
                    Contactar con un instalador
                </a>
            </div>
        </div>
    </header>

    <section class="intro-section">
        <div class="intro-card">
            <span class="intro-badge">Guía de Bienestar, Ahorro y Seguridad en Casa</span>
            <h1>Actualidad eléctrica en Valencia y soluciones prácticas para tu tranquilidad</h1>
            <p class="intro-lead">
                Recopilamos las noticias más relevantes en <strong>Valencia y la Comunidad Valenciana</strong> sobre iluminación LED, ahorro energético, modernización de cuadros eléctricos, electrodomésticos, automatismos y mantenimiento del hogar, acompañadas de consejos sencillos y acceso directo al servicio que necesitas.
            </p>
        </div>
    </section>

    <section class="controls-bar" aria-label="Filtrar noticias por tema">
        <div class="filter-buttons" role="tablist">
            <button class="filter-btn active" data-filter="all" type="button">Todas las noticias ({total_news})</button>
            <button class="filter-btn" data-filter="led" type="button">💡 Iluminación LED y Ahorro</button>
            <button class="filter-btn" data-filter="automatismos" type="button">⚙️ Cuadros, Clima y Potencia</button>
            <button class="filter-btn" data-filter="incendio" type="button">🏡 Instalaciones y Cocina</button>
            <button class="filter-btn" data-filter="cortocircuito" type="button">🔌 Enchufes e Interruptores</button>
            <button class="filter-btn" data-filter="apagon" type="button">⚡ Urgencias y Suministro</button>
            <button class="filter-btn" data-filter="averia" type="button">🛠️ Reparaciones y Averías</button>
        </div>

        <div class="search-box">
            <input type="search" id="newsSearch" class="search-input" placeholder="🔍 Buscar tema, servicio o municipio..." aria-label="Buscar noticias">
        </div>
    </section>

    <main class="main-content">
        <div class="news-grid" id="newsGrid">
            {cards_section_html}
        </div>
    </main>

    <section class="help-section">
        <div class="help-box">
            <div class="help-item">
                <h3>💡 Iluminación LED y ahorro diario</h3>
                <p>Renovamos la iluminación de tu cocina, salón o comercio con tecnología LED de bajo consumo y luces de emergencia homologadas para que ahorres desde el primer día.</p>
            </div>
            <div class="help-item">
                <h3>⚙️ Cuadros eléctricos modernos y seguros</h3>
                <p>Actualizamos tu cuadro general de luces, separamos circuitos y revisamos tus enchufes e interruptores para que disfrutes de tu vivienda sin cortes ni sobresaltos.</p>
            </div>
            <div class="help-item">
                <h3>🤝 Atención cercana en toda Valencia</h3>
                <p>Consulta nuestro <a href="{URL_SERVICIOS}" target="_blank" rel="noopener noreferrer" style="color: var(--google-blue); font-weight: 700;">catálogo completo de servicios eléctricos</a> o revisa <a href="{URL_BARRIOS}" target="_blank" rel="noopener noreferrer" style="color: var(--google-blue); font-weight: 700;">todos los barrios donde trabajamos</a>.</p>
            </div>
        </div>
    </section>

    <footer>
        <div class="footer-inner">
            <p><strong>ElectricistaValencia.Com</strong> · Tu instalador electricista autorizado de confianza en Valencia y Comunidad Valenciana.</p>
            <a href="{URL_CONTACTO}" target="_blank" rel="noopener noreferrer" class="footer-contact-btn">
                📞 Contactar ahora con ElectricistaValencia.Com →
            </a>
        </div>
    </footer>

    <script>
        (function () {{
            const filterButtons = document.querySelectorAll('.filter-btn');
            const searchInput = document.getElementById('newsSearch');
            const cards = document.querySelectorAll('.news-card');

            let activeFilter = 'all';

            function applyFilters() {{
                const query = (searchInput.value || '').trim().toLowerCase();
                cards.forEach(card => {{
                    const category = card.getAttribute('data-category') || '';
                    const text = card.innerText.toLowerCase();
                    const matchesCategory = (activeFilter === 'all') || (category === activeFilter);
                    const matchesSearch = !query || text.includes(query);
                    card.style.display = (matchesCategory && matchesSearch) ? 'flex' : 'none';
                }});
            }}

            filterButtons.forEach(btn => {{
                btn.addEventListener('click', () => {{
                    filterButtons.forEach(b => b.classList.remove('active'));
                    btn.classList.add('active');
                    activeFilter = btn.getAttribute('data-filter') || 'all';
                    applyFilters();
                }});
            }});

            if (searchInput) {{
                searchInput.addEventListener('input', applyFilters);
            }}
        }})();
    </script>
</body>
</html>
"""
    return html_doc


def build_json_payload(news_list: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Construye la estructura limpia y serializable para noticias.json,
    lista para ser consumida mediante fetch() desde un bloque 'Insertar código' en Google Sites.
    """
    now_es = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=1)))
    day_now = now_es.day
    month_now = MESES_ES.get(now_es.month, "")
    year_now = now_es.year
    updated_str = f"{day_now} de {month_now} de {year_now}"

    items_json: List[Dict[str, str]] = []
    for item in news_list:
        raw_url = (item.get("service_url") or URL_SERVICIOS).strip()
        if raw_url.startswith("/"):
            raw_url = "https://www.electricistavalencia.com" + raw_url
        elif not raw_url.startswith("https://www.electricistavalencia.com/"):
            raw_url = URL_SERVICIOS

        items_json.append(
            {
                "id": item.get("id", ""),
                "titulo": item.get("title", ""),
                "fecha": item.get("date_short", ""),
                "fecha_larga": item.get("date_long", ""),
                "fecha_iso": item.get("date_iso", ""),
                "medio": item.get("source", ""),
                "categoria_clave": item.get("category_key", ""),
                "categoria": item.get("category_label", ""),
                "consejo": item.get("advice_comment", ""),
                "recomendacion": item.get("friendly_tip", ""),
                "servicio_nombre": item.get("service_name", ""),
                "texto_boton": item.get("service_btn", ""),
                "url_servicio": raw_url,
            }
        )

    return {
        "actualizado": updated_str,
        "actualizado_iso": now_es.isoformat(),
        "total": len(items_json),
        "urls": {
            "inicio": URL_INICIO,
            "servicios": URL_SERVICIOS,
            "contacto": URL_CONTACTO,
            "barrios": URL_BARRIOS,
        },
        "noticias": items_json,
    }


def main() -> int:
    script_dir = os.path.dirname(os.path.abspath(__file__))
    output_html_path = os.path.join(script_dir, "index.html")
    output_json_path = os.path.join(script_dir, "noticias.json")

    print("=" * 72)
    print("💡 ACTUALIZADOR DE NOTICIAS Y SERVICIOS - ELECTRICISTAVALENCIA.COM")
    print("=" * 72)

    news_items = fetch_news_from_google_rss()
    html_content = build_html(news_items)
    json_payload = build_json_payload(news_items)

    with open(output_html_path, "w", encoding="utf-8") as f:
        f.write(html_content)

    with open(output_json_path, "w", encoding="utf-8") as f:
        json.dump(json_payload, f, ensure_ascii=False, indent=2)

    print(f"[OK] Archivo HTML generado correctamente en: {output_html_path}")
    print(f"[OK] Archivo JSON generado correctamente en: {output_json_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
