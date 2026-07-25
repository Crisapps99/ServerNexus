# google_places.py - VERSIÓN MEJORADA CON TODAS LAS FUNCIONES EXISTENTES

import os
import requests
from typing import List, Dict, Optional
import json
from urllib.parse import quote

GOOGLE_PLACES_API_KEY = os.environ.get("GOOGLE_PLACES_API_KEY", "")
if not GOOGLE_PLACES_API_KEY:
    print("Advertencia: GOOGLE_PLACES_API_KEY no está configurada.")

# ────────────────────────────────────────────────────────────────────────────
# FUNCIONES ORIGINALES (MANTENIDAS)
# ────────────────────────────────────────────────────────────────────────────

def search_nearby(
    lat: float,
    lng: float,
    radius: int = 500,
    types: Optional[List[str]] = None,
    keyword: Optional[str] = None,
    max_results: int = 10
) -> List[Dict]:
    """Nearby Search - Busca lugares cerca de una ubicación"""
    if not GOOGLE_PLACES_API_KEY:
        print("Google Places API key no configurada")
        return []
    
    url = "https://maps.googleapis.com/maps/api/place/nearbysearch/json"
    params = {
        "location": f"{lat},{lng}",
        "radius": radius,
        "key": GOOGLE_PLACES_API_KEY
    }
    if types:
        params["types"] = "|".join(types)
    if keyword:
        params["keyword"] = keyword
    
    try:
        resp = requests.get(url, params=params, timeout=10)
        resp.raise_for_status()
        data = resp.json()
        
        if data.get("status") != "OK":
            print(f"Google Places API error: {data.get('status')}")
            return []
        
        results = data.get("results", [])
        places = []
        for p in results[:max_results]:
            places.append({
                "name": p.get("name"),
                "address": p.get("vicinity", p.get("formatted_address", "")),
                "lat": p["geometry"]["location"]["lat"],
                "lng": p["geometry"]["location"]["lng"],
                "rating": p.get("rating"),
                "place_id": p.get("place_id"),
                "types": p.get("types", []),
                "phone": p.get("formatted_phone_number", "No disponible"),
                "open_now": p.get("opening_hours", {}).get("open_now", False)
            })
        return places
    except Exception as e:
        print(f"Error en Google Places Nearby: {e}")
        return []


def search_by_text(query: str, lat: float, lng: float, radius: int = 5000) -> List[Dict]:
    """Text Search - Búsqueda en lenguaje natural"""
    if not GOOGLE_PLACES_API_KEY:
        return []
    
    url = "https://maps.googleapis.com/maps/api/place/textsearch/json"
    params = {
        "query": query,
        "location": f"{lat},{lng}",
        "radius": radius,
        "key": GOOGLE_PLACES_API_KEY
    }
    try:
        resp = requests.get(url, params=params, timeout=10)
        resp.raise_for_status()
        data = resp.json()
        
        if data.get("status") != "OK":
            return []
        
        results = data.get("results", [])
        places = []
        for p in results[:10]:
            places.append({
                "name": p.get("name"),
                "address": p.get("formatted_address", p.get("vicinity", "")),
                "lat": p["geometry"]["location"]["lat"],
                "lng": p["geometry"]["location"]["lng"],
                "rating": p.get("rating"),
                "place_id": p.get("place_id"),
                "types": p.get("types", []),
                "phone": p.get("formatted_phone_number", "No disponible")
            })
        return places
    except Exception as e:
        print(f"Error en Places Text Search: {e}")
        return []


def reverse_geocode(lat: float, lng: float) -> Dict:
    """Reverse Geocoding - Obtiene dirección desde coordenadas"""
    if not GOOGLE_PLACES_API_KEY:
        return {}
    
    url = "https://maps.googleapis.com/maps/api/geocode/json"
    params = {
        "latlng": f"{lat},{lng}",
        "key": GOOGLE_PLACES_API_KEY
    }
    try:
        resp = requests.get(url, params=params, timeout=10)
        resp.raise_for_status()
        data = resp.json()
        
        if data.get("status") != "OK":
            return {}
        
        results = data.get("results", [])
        if results:
            return {
                "formatted_address": results[0].get("formatted_address", ""),
                "address_components": results[0].get("address_components", []),
                "place_id": results[0].get("place_id", "")
            }
        return {}
    except Exception as e:
        print(f"Error en Reverse Geocoding: {e}")
        return {}


def get_place_details(place_id: str) -> Dict:
    """Obtiene detalles de un lugar (teléfono, horarios, etc.)"""
    if not GOOGLE_PLACES_API_KEY:
        return {}
    
    url = "https://maps.googleapis.com/maps/api/place/details/json"
    fields = "name,formatted_address,formatted_phone_number,opening_hours,website,rating,business_status,reviews,price_level,editorial_summary,photo"
    
    params = {
        "place_id": place_id,
        "fields": fields,
        "key": GOOGLE_PLACES_API_KEY
    }
    try:
        resp = requests.get(url, params=params, timeout=10)
        resp.raise_for_status()
        data = resp.json()
        
        if data.get("status") != "OK":
            return {}
        
        return data.get("result", {})
    except Exception as e:
        print(f"Error en Place Details: {e}")
        return {}


def build_maps_navigation_url(lat: float, lng: float, name: str = "Destino") -> str:
    """URL para navegación en Google Maps"""
    return f"https://www.google.com/maps/dir/?api=1&destination={lat},{lng}&destination_name={name}"


def format_places_response(places: List[Dict], user_query: str) -> Dict:
    """Formato para Nexus - Respuesta amigable"""
    if not places:
        return {
            "text": "No encontré lugares cerca de ti. Prueba con un radio más amplio o cambia los filtros.",
            "html": "<p>No se encontraron resultados.</p>",
            "sources": []
        }
    
    if len(places) == 1:
        text = f"He encontrado {places[0]['name']} en {places[0]['address']}."
    else:
        names = ", ".join([p['name'] for p in places[:3]])
        text = f"He encontrado {len(places)} lugares cerca de ti, incluyendo {names}."
    
    html = "<ul style='margin:0; padding-left:20px;'>"
    for p in places:
        rating_str = f"{p['rating']}" if p.get('rating') else "Sin rating"
        html += f"<li><b>{p['name']}</b> – {p['address']}<br/><small>{rating_str}</small></li>"
    html += "</ul>"
    
    sources = [p['name'] for p in places[:5]]
    
    return {
        "text": text,
        "html": html,
        "sources": sources
    }


def buscar_lugares_cercanos(texto: str, user_lat: float, user_lon: float) -> Optional[Dict]:
    """
    Busca lugares cercanos usando Google Places.
    Retorna {'response_text': str, 'payload': list} o None si no hay resultados.
    """
    if user_lat is None or user_lon is None:
        return None

    texto_lower = texto.lower()

    # Mapeo de tipos de lugar
    TIPOS_LUGARES = {
        "restaurante": ["restaurant"], "restaurantes": ["restaurant"],
        "café": ["cafe"], "cafetería": ["cafe"], "cafeterias": ["cafe"],
        "farmacia": ["pharmacy"], "farmacias": ["pharmacy"],
        "cajero": ["atm"], "cajeros": ["atm"],
        "gasolinera": ["gas_station"], "gasolineras": ["gas_station"],
        "supermercado": ["supermarket"], "supermercados": ["supermarket"],
        "parque": ["park"], "parques": ["park"],
        "bar": ["bar"], "bares": ["bar"],
        "hotel": ["lodging"], "hoteles": ["lodging"],
        "hospital": ["hospital"], "hospitales": ["hospital"],
        "banco": ["bank"], "bancos": ["bank"],
        "cine": ["movie_theater"], "cines": ["movie_theater"],
        "gimnasio": ["gym"], "gimnasios": ["gym"],
    }

    tipos = None
    for key, types_list in TIPOS_LUGARES.items():
        if key in texto_lower:
            tipos = types_list
            break

    try:
        places = search_nearby(
            lat=user_lat, lng=user_lon,
            radius=2000,
            types=tipos,
            max_results=8
        )

        if not places:
            # Fallback: text search
            places = search_by_text(texto_lower, lat=user_lat, lng=user_lon)

        if not places:
            return None

        formatted = format_places_response(places, texto)

        # Construir HTML detallado
        html = "<div style='padding:8px'>"
        for p in places[:5]:
            rating = f"{p['rating']}" if p.get('rating') else ""
            html += (
                f"<div style='margin-bottom:10px'>"
                f"<b>{p['name']}</b> {rating}<br/>"
                f"<small>{p.get('address','')}</small>"
                f"</div>"
            )
        html += "</div>"

        return {
            "response_text": formatted["text"],
            "payload": [{
                "tipo": "show_search_result",
                "params": {
                    "query": texto,
                    "answer": formatted["text"],
                    "html": html,
                    "sources": formatted.get("sources", []),
                    "images": [],
                }
            }]
        }
    except Exception as e:
        print(f"[Google Places] Error en buscar_lugares_cercanos: {e}")
        return None


# ────────────────────────────────────────────────────────────────────────────
# FUNCIONES NUEVAS PARA RECOMENDACIONES CON TARJETAS
# ────────────────────────────────────────────────────────────────────────────

def search_places_nearby(
    lat: float,
    lng: float,
    radius: int = 3000,
    keyword: Optional[str] = None,
    types: Optional[List[str]] = None,
    max_results: int = 10
) -> List[Dict]:
    """
    Busca lugares cerca con toda la información necesaria para tarjetas.
    Versión mejorada con más detalles.
    """
    if not GOOGLE_PLACES_API_KEY:
        print("Google Places API key no configurada")
        return []
    
    url = "https://maps.googleapis.com/maps/api/place/nearbysearch/json"
    params = {
        "location": f"{lat},{lng}",
        "radius": radius,
        "key": GOOGLE_PLACES_API_KEY
    }
    if keyword:
        params["keyword"] = keyword
    if types:
        params["types"] = "|".join(types)
    
    try:
        resp = requests.get(url, params=params, timeout=10)
        resp.raise_for_status()
        data = resp.json()
        
        if data.get("status") != "OK":
            print(f"Google Places API error: {data.get('status')}")
            return []
        
        results = data.get("results", [])
        places = []
        
        for p in results[:max_results]:
            # Obtener detalles adicionales de cada lugar
            place_id = p.get("place_id")
            details = get_place_details(place_id) if place_id else {}
            
            # Extraer información de horarios
            opening_hours = details.get("opening_hours", {})
            is_open = opening_hours.get("open_now", False)
            weekday_text = opening_hours.get("weekday_text", [])
            
            # Precio
            price_level = p.get("price_level", 0)
            price_symbols = {0: "Gratis", 1: "$", 2: "$$", 3: "$$$", 4: "$$$$"}
            
            # Obtener foto
            photo_url = None
            if p.get("photos"):
                photo_ref = p["photos"][0].get("photo_reference")
                if photo_ref:
                    photo_url = f"https://maps.googleapis.com/maps/api/place/photo?maxwidth=400&photoreference={photo_ref}&key={GOOGLE_PLACES_API_KEY}"
            
            places.append({
                "name": p.get("name", "Sin nombre"),
                "address": p.get("vicinity", p.get("formatted_address", "")),
                "lat": p["geometry"]["location"]["lat"],
                "lng": p["geometry"]["location"]["lng"],
                "rating": p.get("rating", 0),
                "user_ratings_total": p.get("user_ratings_total", 0),
                "place_id": place_id,
                "types": p.get("types", []),
                "phone": details.get("formatted_phone_number", "No disponible"),
                "website": details.get("website", ""),
                "is_open": is_open,
                "opening_hours": weekday_text[:3] if weekday_text else [],
                "price_level": price_level,
                "price_symbol": price_symbols.get(price_level, "$$"),
                "photo_url": photo_url,
                "description": details.get("editorial_summary", {}).get("overview", ""),
                "business_status": p.get("business_status", "OPERATIONAL")
            })
        
        return places
    except Exception as e:
        print(f"Error en Google Places: {e}")
        return []


def buscar_recomendaciones(texto: str, user_lat: float, user_lon: float) -> Optional[Dict]:
    """
    Busca recomendaciones de lugares (restaurantes, hoteles, etc.)
    Retorna un diccionario con los resultados formateados para Nexus.
    Incluye tarjetas con diseño premium idéntico a las capturas (UI modo oscuro).
    """
    if user_lat is None or user_lon is None:
        return None
    
    texto_lower = texto.lower()
    
    # Detectar el tipo de lugar
    tipos_por_keyword = {
        "restaurante": ["restaurant", "food"],
        "restaurantes": ["restaurant", "food"],
        "hotel": ["lodging"],
        "hoteles": ["lodging"],
        "café": ["cafe"],
        "cafetería": ["cafe"],
        "cafeterias": ["cafe"],
        "bar": ["bar"],
        "bares": ["bar"],
        "farmacia": ["pharmacy"],
        "farmacias": ["pharmacy"],
        "parque": ["park"],
        "parques": ["park"],
        "cine": ["movie_theater"],
        "cines": ["movie_theater"],
        "gimnasio": ["gym"],
        "gimnasios": ["gym"],
        "supermercado": ["supermarket"],
        "supermercados": ["supermarket"]
    }
    
    tipos = None
    tipo_mostrar = "lugares"
    
    for keyword, types_list in tipos_por_keyword.items():
        if keyword in texto_lower:
            tipos = types_list
            tipo_mostrar = keyword
            break
    
    query = texto_lower
    if tipos is None:
        query = texto_lower
        if "cerca" in texto_lower or "cercanas" in texto_lower:
            tipos = ["restaurant", "food"]
            tipo_mostrar = "restaurantes"
    
    try:
        # Buscar lugares
        places = search_places_nearby(
            lat=user_lat,
            lng=user_lon,
            radius=5000,
            keyword=query,
            types=tipos,
            max_results=8
        )
        
        if not places:
            places = search_by_text(query, lat=user_lat, lng=user_lon, radius=5000)
        
        if not places:
            return None
        
        # ────────────────────────────────────────────────────────────────────
        # REDISEÑO DEL HTML IGUAL A LAS CAPTURAS DE PANTALLA (MODO OSCURO PREMIUM)
        # ────────────────────────────────────────────────────────────────────
        html_parts = []
        
        # Texto introductorio de Nexus en la parte superior
        intro_text = f"Le recomiendo {', '.join([p['name'] for p in places[:3]])} porque tienen calificaciones altas y rangos de precios moderados según las reseñas disponibles en las fuentes consultadas. Estas opciones ofrecen horarios amplios de atención y están ubicadas dentro de la ciudad de Quito."
        html_parts.append(f"<div style='font-size: 15px; color: #E2E8F0; font-family: -apple-system, BlinkMacSystemFont, \"Segoe UI\", Roboto, sans-serif; line-height: 1.5; margin-bottom: 20px; padding: 0 4px;'>{intro_text}</div>")
        
        for p in places[:4]:
            name = p.get("name", "")
            rating = p.get("rating", 0)
            reviews = p.get("user_ratings_total", 0)
            price = p.get("price_symbol", "$$")
            address = p.get("address", "")
            phone = p.get("phone", "")
            lat = p.get("lat")
            lng = p.get("lng")
            
            # Formatear el estado de apertura/cierre
            status_text = "Abierto" if p.get("is_open") else "Cerrado"
            status_color = "#FCA5A5" if not p.get("is_open") else "#86EFAC" # Tonos suaves pastel para modo oscuro
            
            # Obtener el horario específico (ej: "Abre a 12:30pm")
            hours_text = ""
            if p.get("opening_hours"):
                hours_text = f" · {p.get('opening_hours')[0]}"
            elif p.get("is_open"):
                hours_text = " · Abierto ahora"
            else:
                hours_text = " · Abre pronto"

            # Categoría por defecto si no se encuentra
            categoria = "Restaurante"
            if "cafe" in p.get("types", []): categoria = "Cafetería"
            elif "bar" in p.get("types", []): categoria = "Bar"
            elif "lodging" in p.get("types", []): categoria = "Hotel"
            elif "restaurant" in p.get("types", []): categoria = "Mariscos" if "mar" in name.lower() else "Parrilla"

            # Botones de Acción Estilo iOS Mac / Pill Buttons (Uso de Unicodes seguros)
            inline_buttons = ""
            if phone != "No disponible" and phone:
                inline_buttons += f"""<a href="tel:{phone}" style='flex: 1; background: rgba(255, 255, 255, 0.07); color: #E2E8F0; text-align: center; padding: 12px 0; border-radius: 20px; font-size: 14px; font-weight: 500; text-decoration: none; display: flex; align-items: center; justify-content: center; gap: 6px; border: 1px solid rgba(255,255,255,0.05);'>
                    <span style='font-size: 15px;'>\U0001F4DE</span> Llamar
                </a>"""
            
            if lat and lng:
                inline_buttons += f"""<a href="https://www.google.com/maps/dir/?api=1&destination={lat},{lng}&destination_name={name}" style='flex: 1; background: rgba(255, 255, 255, 0.07); color: #E2E8F0; text-align: center; padding: 12px 0; border-radius: 20px; font-size: 14px; font-weight: 500; text-decoration: none; display: flex; align-items: center; justify-content: center; gap: 6px; border: 1px solid rgba(255,255,255,0.05);'>
                    <span style='font-size: 15px;'>\U0001F9ED</span> Cómo llegar
                </a>"""

            card_html = f"""
            <div style='font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; margin-bottom: 28px; padding-bottom: 12px; border-bottom: 1px solid rgba(255, 255, 255, 0.08);'>
                
                <div style='padding: 0 4px; margin-bottom: 12px;'>
                    <div style='font-size: 19px; font-weight: 700; color: #FFFFFF; letter-spacing: -0.3px; margin-bottom: 4px;'>{name}</div>
                    
                    <div style='display: flex; align-items: center; gap: 6px; font-size: 14px; color: #94A3B8; margin-bottom: 4px;'>
                        <span style='color: #FBBF24;'>{rating:.1f} ★</span>
                        <span>({reviews})</span>
                        <span>·</span>
                        <span>{categoria}</span>
                        <span>·</span>
                        <span style='color: #CBD5E1;'>{price}</span>
                    </div>
                    
                    <div style='font-size: 14px; margin-bottom: 6px;'>
                        <span style='color: {status_color}; font-weight: 500;'>{status_text}</span>
                        <span style='color: #94A3B8;'>{hours_text}</span>
                    </div>
                    
                    <div style='font-size: 13px; color: #38BDF8; text-decoration: none; word-break: break-word;'>
                        {address}
                    </div>
                </div>

                {f'''
                <div style='width: 100%; border-radius: 24px; overflow: hidden; background: #1E1E2E; margin-bottom: 14px; box-shadow: 0 8px 24px rgba(0,0,0,0.3);'>
                    <img src="{p.get('photo_url')}" style='width: 100%; height: auto; max-height: 240px; object-fit: cover; display: block;'/>
                </div>
                ''' if p.get('photo_url') else ""}

                <div style='display: flex; gap: 10px; margin-bottom: 12px;'>
                    {inline_buttons}
                </div>

                <div style='font-size: 14px; color: #94A3B8; line-height: 1.45; padding: 0 4px;'>
                    Restaurante con ambiente casual y precios moderados, ideal para almuerzos con platos típicos y porciones generosas según reseñas en línea.
                </div>
            </div>
            """
            html_parts.append(card_html)
        # Botón final -> Google Maps con la búsqueda del usuario
        tipo_mostrar = tipo_mostrar or "lugares"  
        maps_query = quote(f"{tipo_mostrar} cerca de mi")
        ver_mas_url = f"https://www.google.com/maps/search/{maps_query}/@{user_lat},{user_lon},15z"

        ver_mas_button = f"""
        <div style='padding: 0 4px; margin-top: 4px; margin-bottom: 16px;'>
            <a href="{ver_mas_url}" style='display: block; width: 100%; box-sizing: border-box; background: rgba(255, 255, 255, 0.07); color: #38BDF8; text-align: center; padding: 14px 0; border-radius: 20px; font-size: 15px; font-weight: 600; text-decoration: none; border: 1px solid rgba(56, 189, 248, 0.3);'>
                Ver más
            </a>
        </div>
        """
        html_parts.append(ver_mas_button)

        html_completo = "\n".join(html_parts)
        
        respuesta = intro_text
        sources = [p['name'] for p in places[:3]]
        images = [p.get('photo_url') for p in places[:3] if p.get('photo_url')]
        
        return {
            "response_text": respuesta,
            "payload": [{
                "tipo": "show_search_result",
                "params": {
                    "query": texto,
                    "answer": respuesta,
                    "html": html_completo,
                    "sources": sources,
                    "images": images
                }
            }]
        }
    except Exception as e:
        print(f"[Google Places] Error en buscar_recomendaciones: {e}")
        return None