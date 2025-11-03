"""
Scraper para obtener datos de licitaciones de comprasapps.mendoza.gov.ar
Usa la API GeneXus con tokens de autenticación
"""
import requests
import json
import pandas as pd
import re
from bs4 import BeautifulSoup
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from webdriver_manager.chrome import ChromeDriverManager
import time


def get_licitaciones_mendoza_data():
    """
    Extrae los datos de la tabla de licitaciones de comprasapps.mendoza.gov.ar
    Usa la API GeneXus con autenticación por tokens
    """
    base_url = "https://comprasapps.mendoza.gov.ar/Compras/servlet/hli00049"
    
    # Headers para simular un navegador
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/141.0.0.0 Safari/537.36',
        'Accept': 'application/json, text/javascript, */*; q=0.01',
        'Accept-Language': 'es-ES,es;q=0.9,en;q=0.8',
        'Accept-Encoding': 'gzip, deflate, br',
        'Content-Type': 'application/x-www-form-urlencoded; charset=UTF-8',
        'Origin': 'https://comprasapps.mendoza.gov.ar',
        'Referer': 'https://comprasapps.mendoza.gov.ar/Compras/servlet/hli00049',
        'X-Requested-With': 'XMLHttpRequest',
        'Connection': 'keep-alive',
        'Sec-Fetch-Dest': 'empty',
        'Sec-Fetch-Mode': 'cors',
        'Sec-Fetch-Site': 'same-origin'
    }
    
    try:
        # Primero hacer un GET para obtener los tokens de sesión
        print("Obteniendo tokens de autenticación...")
        session = requests.Session()
        
        # GET inicial para obtener cookies y tokens
        response_get = session.get(base_url, headers=headers, timeout=30)
        response_get.raise_for_status()
        
        # Parsear el HTML para extraer tokens del formulario
        soup = BeautifulSoup(response_get.text, 'html.parser')
        
        # Buscar inputs ocultos con tokens
        gx_ajax_iv = None
        ajax_security_token = None
        gx_auth_token = None
        
        # Buscar en el HTML los valores de los tokens
        # Los tokens están en inputs hidden o en scripts
        html_text = response_get.text
        
        # Buscar GX_AJAX_IV - puede estar en formato "GX_AJAX_IV":"valor" o name="GX_AJAX_IV" value="valor"
        gx_ajax_iv_match = re.search(r'["\']GX_AJAX_IV["\']\s*:\s*["\']([^"\']{16,})', html_text)
        if not gx_ajax_iv_match:
            gx_ajax_iv_match = re.search(r'name=["\']GX_AJAX_IV["\'].*?value=["\']([^"\']+)', html_text)
        if gx_ajax_iv_match:
            gx_ajax_iv = gx_ajax_iv_match.group(1)
        
        # Buscar AJAX_SECURITY_TOKEN
        security_token_match = re.search(r'["\']AJAX_SECURITY_TOKEN["\']\s*:\s*["\']([^"\']{32,})', html_text)
        if not security_token_match:
            security_token_match = re.search(r'name=["\']AJAX_SECURITY_TOKEN["\'].*?value=["\']([^"\']+)', html_text)
        if security_token_match:
            ajax_security_token = security_token_match.group(1)
        
        # Buscar GX_AUTH_HLI00049
        auth_token_match = re.search(r'["\']GX_AUTH_HLI00049["\']\s*:\s*["\']([^"\']+)', html_text)
        if not auth_token_match:
            auth_token_match = re.search(r'name=["\']GX_AUTH_HLI00049["\'].*?value=["\']([^"\']+)', html_text)
        if auth_token_match:
            gx_auth_token = auth_token_match.group(1)
        
        # También buscar en inputs hidden
        hidden_inputs = soup.find_all('input', type='hidden')
        for inp in hidden_inputs:
            name = inp.get('name', '')
            value = inp.get('value', '')
            if name == 'GX_AJAX_IV' and not gx_ajax_iv:
                gx_ajax_iv = value
            if name == 'AJAX_SECURITY_TOKEN' and not ajax_security_token:
                ajax_security_token = value
            if 'GX_AUTH_HLI00049' in name and not gx_auth_token:
                gx_auth_token = value
        
        # Si aún no se encuentran, usar Selenium para obtenerlos
        if not gx_ajax_iv or not ajax_security_token:
            print("Usando Selenium para obtener tokens...")
            chrome_options = Options()
            chrome_options.add_argument('--headless')
            chrome_options.add_argument('--no-sandbox')
            chrome_options.add_argument('--disable-dev-shm-usage')
            chrome_options.add_argument('--disable-gpu')
            chrome_options.add_argument('user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36')
            
            driver = None
            try:
                service = Service(ChromeDriverManager().install())
                driver = webdriver.Chrome(service=service, options=chrome_options)
                driver.get(base_url)
                time.sleep(5)  # Esperar más tiempo
                
                # Ejecutar JavaScript para obtener los tokens del objeto window
                try:
                    gx_ajax_iv_js = driver.execute_script("""
                        if (window.GX_AJAX_IV) {
                            return window.GX_AJAX_IV;
                        }
                        return '';
                    """)
                    if gx_ajax_iv_js and not gx_ajax_iv:
                        gx_ajax_iv = str(gx_ajax_iv_js)
                except:
                    pass
                
                try:
                    ajax_security_token_js = driver.execute_script("""
                        if (window.AJAX_SECURITY_TOKEN) {
                            return window.AJAX_SECURITY_TOKEN;
                        }
                        return '';
                    """)
                    if ajax_security_token_js and not ajax_security_token:
                        ajax_security_token = str(ajax_security_token_js)
                except:
                    pass
                
                # Si no están en window, buscar en el HTML
                if not gx_ajax_iv or not ajax_security_token:
                    html = driver.page_source
                    # Buscar con regex en el HTML
                    if not gx_ajax_iv:
                        match = re.search(r'["\']GX_AJAX_IV["\']\s*:\s*["\']([^"\']{16,})', html)
                        if match:
                            gx_ajax_iv = match.group(1)
                    if not ajax_security_token:
                        match = re.search(r'["\']AJAX_SECURITY_TOKEN["\']\s*:\s*["\']([^"\']{32,})', html)
                        if match:
                            ajax_security_token = match.group(1)
            finally:
                if driver:
                    driver.quit()
        
        # Validar y limpiar tokens
        # Si los tokens son objetos JSON, necesitamos extraer el valor real
        def clean_token(token):
            if not token:
                return None
            token = str(token).strip()
            # Si es un objeto JSON, intentar parsearlo
            if token.startswith('{'):
                try:
                    token_obj = json.loads(token)
                    # Si es un dict, buscar valores de string en él
                    if isinstance(token_obj, dict):
                        # Buscar cualquier valor que sea un string largo (probablemente el token)
                        for key, value in token_obj.items():
                            if isinstance(value, str) and len(value) >= 16:
                                return value
                        return None
                except:
                    pass
            # Si es un string normal, limpiarlo
            token = token.strip('"').strip("'").strip()
            return token if len(token) >= 16 else None
        
        gx_ajax_iv = clean_token(gx_ajax_iv)
        ajax_security_token = clean_token(ajax_security_token)
        
        # Si aún no tenemos tokens válidos, buscar de nuevo en el HTML con más cuidado
        if not gx_ajax_iv or not ajax_security_token:
            print("Buscando tokens con método alternativo...")
            # Buscar patrones más específicos en el HTML
            html_text = response_get.text
            
            # Buscar en formato: "GX_AJAX_IV":"valor_de_16_caracteres"
            if not gx_ajax_iv:
                # Buscar un string de exactamente 16 caracteres hexadecimales después de GX_AJAX_IV
                gx_pattern = re.search(r'["\']GX_AJAX_IV["\']\s*:\s*["\']([A-F0-9]{16})["\']', html_text)
                if gx_pattern:
                    gx_ajax_iv = gx_pattern.group(1)
            
            if not ajax_security_token:
                # Buscar un string largo (64+ caracteres hexadecimales) después de AJAX_SECURITY_TOKEN
                sec_pattern = re.search(r'["\']AJAX_SECURITY_TOKEN["\']\s*:\s*["\']([A-Fa-f0-9]{64,})["\']', html_text)
                if sec_pattern:
                    ajax_security_token = sec_pattern.group(1)
        
        if not gx_ajax_iv or not ajax_security_token:
            raise Exception("No se pudieron obtener los tokens de autenticación necesarios")
        
        # Validar longitud mínima
        if len(gx_ajax_iv) < 16:
            raise Exception(f"Token GX_AJAX_IV inválido (muy corto, longitud {len(gx_ajax_iv)}): {gx_ajax_iv[:50]}")
        if len(ajax_security_token) < 32:
            raise Exception(f"Token AJAX_SECURITY_TOKEN inválido (muy corto, longitud {len(ajax_security_token)}): {ajax_security_token[:50]}")
        
        print(f"Tokens obtenidos: GX_AJAX_IV={gx_ajax_iv[:30]}..., SECURITY_TOKEN={ajax_security_token[:30]}...")
        
        # Agregar tokens a los headers
        if ajax_security_token:
            headers['ajax_security_token'] = ajax_security_token
        if gx_auth_token:
            headers['x-gxauth-token'] = gx_auth_token
        
        # Preparar datos base para el POST
        base_post_data = {
            'GX_AJAX_IV': gx_ajax_iv,
            'AJAX_SECURITY_TOKEN': ajax_security_token,
            'GX_AJAX_KEY': 'FF6A3AFFFFFF21FFFFFF6E543A0AFF13',  # Puede necesitar obtenerse dinámicamente
            'sCallerURL': '',
            'GX_RES_PROVIDER': 'com.genexus.webpanels.GXResourceProvider',
            'GX_THEME': 'ThemeSidico16',
            'GX_CLI_NAV': 'true',
            'GX_WEBSOCKET_ID': '0',
            'GX_CMP_OBJS': '{}',
            'vEJER': '0',  # Ejercicio
            'vLICNRO': '0',  # Número de licitación
            'vLICUCFIL': '0',  # CUC
            'vFCHDESDE': '  /  /  ',  # Fecha desde
            'vFCHHASTA': '  /  /  ',  # Fecha hasta
            'vESTFILTRO': 'V',  # Estado: V=Vigente
            'vLICABCONTIPOSEL': '',  # Tipo de contratación
            'vLICUC': '0',
            'vFINANSEL': '',
            'vLICAALQUILERSEL': '',
            'LICITACIONES_nEOF': 'false',
            'GX_FocusControl': 'vEJER'
        }
        
        # Función para hacer POST con paginación
        def fetch_page(first_record_on_page, event_name=None, gxstate=None):
            post_data = base_post_data.copy()
            post_data['LICITACIONES_nFirstRecordOnPage'] = str(first_record_on_page)
            
            # Incluir el GXState si está disponible (necesario para mantener el estado entre páginas)
            if gxstate:
                post_data['GXState'] = gxstate
            
            # Si es una navegación de página, agregar el evento
            if event_name:
                post_data['_EventName'] = event_name
                if event_name == 'ELICITACIONESPAGING.':
                    post_data['LICITACIONESPAGING'] = 'NEXT'
                    # GeneXus puede requerir estos parámetros para eventos de grid
                    post_data['_EventGridId'] = 'LICITACIONES'
                    post_data['_EventRowId'] = ''
            
            # Debug: mostrar qué se está enviando
            print(f"[DEBUG] Enviando POST con first_record={first_record_on_page}, event_name={event_name}")
            print(f"[DEBUG] LICITACIONES_nFirstRecordOnPage={post_data.get('LICITACIONES_nFirstRecordOnPage')}")
            if gxstate:
                print(f"[DEBUG] GXState incluido (longitud: {len(gxstate)} caracteres)")
            if '_EventName' in post_data:
                print(f"[DEBUG] _EventName={post_data['_EventName']}, LICITACIONESPAGING={post_data.get('LICITACIONESPAGING', 'N/A')}")
            
            max_retries = 3
            for attempt in range(max_retries):
                try:
                    response_post = session.post(
                        base_url,
                        data=post_data,
                        headers=headers,
                        timeout=60,
                        allow_redirects=True
                    )
                    response_post.raise_for_status()
                    return response_post
                except requests.exceptions.ConnectionError as e:
                    if attempt < max_retries - 1:
                        print(f"Error de conexión (intento {attempt + 1}/{max_retries}), reintentando...")
                        time.sleep(2)
                    else:
                        raise Exception(f"Error de conexión después de {max_retries} intentos: {str(e)}")
                except requests.exceptions.Timeout:
                    if attempt < max_retries - 1:
                        print(f"Timeout (intento {attempt + 1}/{max_retries}), reintentando...")
                        time.sleep(2)
                    else:
                        raise Exception(f"Timeout después de {max_retries} intentos")
                except Exception as e:
                    if attempt < max_retries - 1:
                        print(f"Error (intento {attempt + 1}/{max_retries}): {str(e)}, reintentando...")
                        time.sleep(2)
                    else:
                        raise
            
            return None
        
        # Obtener solo 50 registros (5 páginas de 10 registros cada una)
        print("Obteniendo datos de licitaciones (50 registros máximo)...")
        all_licitaciones_data = []
        page_size = 10  # Tamaño de página del servidor
        max_records = 50  # Máximo de registros a obtener
        first_record = 0
        page_num = 1
        current_gxstate = None  # Mantener el estado de GeneXus entre páginas
        
        while len(all_licitaciones_data) < max_records:
            print(f"Obteniendo página {page_num} (registros desde {first_record}, total obtenidos: {len(all_licitaciones_data)})...")
            
            # Primera página: sin evento de paginación
            # Páginas siguientes: usar evento ELICITACIONESPAGING
            event_name = None if first_record == 0 else 'ELICITACIONESPAGING.'
            response_post = fetch_page(first_record, event_name, current_gxstate)
            
            if not response_post:
                print(f"No se pudo obtener la página {page_num}")
                break
            
            # Parsear la respuesta de esta página
            response_text = response_post.text
            response_json = None
            page_licitaciones_data = []  # Datos de esta página
            current_page_first_record = first_record  # Guardar para usar más adelante
        
            print(f"Tipo de respuesta: {response_post.headers.get('Content-Type', 'unknown')}")
            print(f"Tamaño de respuesta: {len(response_text)} caracteres")
            
            # Intentar parsear como JSON directo
            try:
                response_json = response_post.json()
                print("Respuesta parseada como JSON exitosamente")
            except json.JSONDecodeError:
                print("La respuesta no es JSON válido, intentando extraer JSON del contenido...")
            
            # Método 1: Buscar JSON embebido en HTML/JavaScript
            # Buscar patrones como: var data = {...}; o { ... "LICITACIONES" ... }
            json_patterns = [
                r'\{[^{}]*"LICITACIONES"[^{}]*\{[^{}]*"Columns"[^{}]*\}',  # JSON simple con LICITACIONES
                r'var\s+\w+\s*=\s*(\{.*?"LICITACIONES".*?\})',  # Variable JavaScript
                r'GX_CMP_OBJS\s*=\s*(\{.*?\})',  # Objeto GX_CMP_OBJS
                r'(\{.*?"LICITACIONES".*?\})',  # Cualquier objeto con LICITACIONES
            ]
            
            for pattern in json_patterns:
                json_match = re.search(pattern, response_text, re.DOTALL | re.IGNORECASE)
                if json_match:
                    try:
                        json_str = json_match.group(1) if json_match.groups() else json_match.group(0)
                        # Limpiar el JSON (quitar posibles comentarios, trailing commas, etc.)
                        json_str = json_str.strip()
                        # Si tiene comillas escapadas, intentar parsearlo
                        response_json = json.loads(json_str)
                        print(f"JSON extraído usando patrón: {pattern[:50]}...")
                        break
                    except json.JSONDecodeError as e:
                        print(f"Error al parsear JSON extraído: {str(e)[:100]}")
                        continue
            
            # Método 2: Si no se encontró, buscar en el HTML completo
            if not response_json:
                # Intentar encontrar cualquier objeto JSON grande
                # Buscar desde el primer { hasta el último } que contenga "LICITACIONES"
                start_idx = response_text.find('"LICITACIONES"')
                if start_idx > 0:
                    # Buscar hacia atrás el { inicial
                    brace_start = response_text.rfind('{', 0, start_idx)
                    # Buscar hacia adelante el } final
                    brace_end = response_text.find('}', start_idx)
                    if brace_start >= 0 and brace_end > brace_start:
                        # Buscar el } final más lejano que corresponda
                        brace_count = 0
                        for i in range(brace_start, len(response_text)):
                            if response_text[i] == '{':
                                brace_count += 1
                            elif response_text[i] == '}':
                                brace_count -= 1
                                if brace_count == 0:
                                    brace_end = i + 1
                                    break
                        
                        json_str = response_text[brace_start:brace_end]
                        try:
                            response_json = json.loads(json_str)
                            print("JSON extraído del HTML usando búsqueda de llaves")
                        except:
                            pass
            
            # Método 3: Buscar en inputs hidden - LicitacionesContainerDataV
            # Primero parsear el HTML para obtener el GXState
            soup_response = None
            if not response_json:
                try:
                    soup_response = BeautifulSoup(response_text, 'html.parser')
                    
                    # Buscar el input hidden con LicitacionesContainerDataV
                    licitaciones_input = soup_response.find('input', {'name': 'LicitacionesContainerDataV'})
                    if licitaciones_input:
                        data_value = licitaciones_input.get('value', '')
                        if data_value:
                            # El valor es un array JSON de arrays
                            try:
                                licitaciones_array = json.loads(data_value)
                                print(f"Datos encontrados en LicitacionesContainerDataV: {len(licitaciones_array)} licitaciones")
                                
                                # Convertir el array a formato que podamos procesar
                                # Estructura del array: [Identificador, Tipo, Rep licitadora, Rep destino, ..., Fecha, Hora, Estado, Motivo, ..., PNGs, Ejercicio, Número, ..., Tipo, CUC]
                                # Ejemplo: ["50/2025-612","Licitación pública",...,"04/11/25","11:00","1","Vigente","","","/vermas.png","/ActionDisabled.png","2025","50","0","4","612",...]
                                # Índices: 0=Identificador, 1=Tipo, 2=Rep licitadora, 4=Rep destino, 6=Fecha, 7=Hora, 9=Estado, 10=Motivo
                                # 12=vermas.png, 13=ActionDisabled.png, 14=Ejercicio, 15=Número, 16=?, 17=Tipo (1 o 4), 19=CUC
                                
                                # Debug: mostrar identificadores de esta página
                                identificadores_page = [str(row[0]).strip() if len(row) > 0 else '' for row in licitaciones_array[:5]]  # Primeros 5
                                print(f"[DEBUG] Identificadores recibidos en esta página (primeros 5): {identificadores_page}")
                                
                                for row in licitaciones_array:
                                    if len(row) >= 11:
                                        # Extraer datos básicos
                                        licitacion = {
                                            'Identificador': str(row[0]).strip() if len(row) > 0 else '',
                                            'Tipo': str(row[1]).strip() if len(row) > 1 else '',
                                            'Repartición licitadora': str(row[2]).strip() if len(row) > 2 else '',
                                            'Repartición destino': str(row[4]).strip() if len(row) > 4 else '',
                                            'Fecha': str(row[6]).strip() if len(row) > 6 else '',
                                            'Hora': str(row[7]).strip() if len(row) > 7 else '',
                                            'Estado': str(row[9]).strip() if len(row) > 9 else '',
                                            'Motivo del llamado': str(row[10]).strip() if len(row) > 10 else '',
                                        }
                                        
                                        # Extraer datos adicionales para construir la URL del detalle
                                        # Estos están después de ActionDisabled.png (índice 13)
                                        # Índices: 14=Ejercicio, 15=Número, 17=Tipo (1 o 4), 19=CUC
                                        # Ejemplo: ["50/2025-612",...,"/ActionDisabled.png","2025","50","0","4","612",...]
                                        ejercicio = str(row[14]).strip() if len(row) > 14 and row[14] not in [None, '', 'None'] else ''
                                        numero = str(row[15]).strip() if len(row) > 15 and row[15] not in [None, '', 'None'] else ''
                                        tipo_lic = str(row[17]).strip() if len(row) > 17 and row[17] not in [None, '', 'None'] else ''
                                        cuc = str(row[19]).strip() if len(row) > 19 and row[19] not in [None, '', 'None'] else ''
                                        
                                        # Si no se encuentran en los índices esperados, intentar parsear desde el Identificador
                                        if not ejercicio or not numero or not cuc:
                                            # Identificador tiene formato: "50/2025-612" (numero/ejercicio-cuc)
                                            identificador = licitacion['Identificador']
                                            match = re.match(r'(\d+)/(\d+)-(\d+)', identificador)
                                            if match:
                                                num_match, ejer_match, cuc_match = match.groups()
                                                if not numero:
                                                    numero = num_match
                                                if not ejercicio:
                                                    ejercicio = ejer_match
                                                if not cuc:
                                                    cuc = cuc_match
                                                # Si no tenemos tipo_lic, usar 4 como default (Licitación pública)
                                                if not tipo_lic:
                                                    tipo_lic = '4'
                                        
                                        # Agregar columnas internas
                                        licitacion['_ejercicio'] = ejercicio
                                        licitacion['_numero'] = numero
                                        licitacion['_tipo_lic'] = tipo_lic
                                        licitacion['_cuc'] = cuc
                                        
                                        page_licitaciones_data.append(licitacion)
                                
                                # Los datos se agregarán después, fuera de este bloque
                                # Solo crear un objeto JSON simulado para continuar con el flujo si es necesario
                                if page_licitaciones_data:
                                    print(f"Se extrajeron {len(page_licitaciones_data)} licitaciones de LicitacionesContainerDataV de la página {page_num}")
                                    response_json = {'LICITACIONES': {'Columns': [], 'Count': len(page_licitaciones_data)}}
                            except json.JSONDecodeError as e:
                                print(f"Error al parsear LicitacionesContainerDataV: {str(e)[:100]}")
                except Exception as e:
                    print(f"Error al buscar en HTML: {str(e)[:100]}")
                    
            # Extraer y actualizar GXState para mantenerlo entre páginas (importante para GeneXus)
            # Esto debe hacerse después de procesar los datos pero antes de continuar
            if soup_response is None:
                try:
                    soup_response = BeautifulSoup(response_text, 'html.parser')
                except:
                    pass
            
            if soup_response:
                gxstate_input = soup_response.find('input', {'name': 'GXState'})
                if gxstate_input:
                    gxstate_value = gxstate_input.get('value', '')
                    if gxstate_value:
                        try:
                            # Decodificar HTML entities
                            import html
                            gxstate_decoded = html.unescape(gxstate_value)
                            gxstate_json = json.loads(gxstate_decoded)
                            
                            # Actualizar el valor de LICITACIONES_nFirstRecordOnPage en GXState
                            if 'LICITACIONES_nFirstRecordOnPage' in gxstate_json:
                                gxstate_json['LICITACIONES_nFirstRecordOnPage'] = str(current_page_first_record)
                            
                            # Guardar el GXState actualizado para la siguiente página
                            current_gxstate = json.dumps(gxstate_json)
                            print(f"[DEBUG] GXState actualizado con first_record={current_page_first_record}")
                            
                            # También buscar LicitacionesContainerData en GXState si no tenemos datos
                            if not page_licitaciones_data and 'LicitacionesContainerData' in gxstate_json:
                                licitaciones_data_obj = json.loads(gxstate_json['LicitacionesContainerData'])
                                if 'Columns' in licitaciones_data_obj:
                                    response_json = {'LICITACIONES': licitaciones_data_obj}
                                    print("Datos encontrados en GXState -> LicitacionesContainerData")
                        except Exception as e:
                            print(f"Error al procesar GXState: {str(e)[:100]}")
                            # Si falla, mantener el valor anterior
                            if not current_gxstate and gxstate_value:
                                current_gxstate = gxstate_value
            
            # Método 4: Si aún no se encontró, guardar el HTML para depuración
            if not response_json and not page_licitaciones_data:
                debug_file = f'debug_mendoza_response_page_{page_num}.html'
                with open(debug_file, 'w', encoding='utf-8') as f:
                    f.write(response_text)
                print(f"Respuesta guardada en {debug_file} para depuración")
            
            # Si ya extrajimos datos de LicitacionesContainerDataV, no necesitamos parsear JSON
            if page_licitaciones_data:
                print(f"Ya se extrajeron {len(page_licitaciones_data)} licitaciones de la página {page_num}, saltando parsing de JSON")
            elif not response_json:
                raise Exception(f"No se pudo parsear la respuesta como JSON. Tipo de contenido: {response_post.headers.get('Content-Type', 'unknown')}. Primeros 500 caracteres: {response_text[:500]}")
            
            # Extraer datos de licitaciones (si no se extrajeron ya)
            if not page_licitaciones_data:
                # Método 1: Usar la sección "Columns" si existe
                if response_json and 'LICITACIONES' in response_json and 'Columns' in response_json['LICITACIONES']:
                    columns = response_json['LICITACIONES']['Columns']
                    count = response_json['LICITACIONES'].get('Count', 0)
                    
                    print(f"Encontradas {count} licitaciones en formato Columns")
                    
                    # Las columnas están en formato: [{"Value": "...", "Enabled": "0"}, ...]
                    # Cada grupo de ~24 columnas representa una licitación
                    columns_per_row = 24  # Basado en el ejemplo del usuario
                    num_licitaciones = len(columns) // columns_per_row if columns_per_row > 0 else 0
                    
                    for i in range(num_licitaciones):
                        start_idx = i * columns_per_row
                        end_idx = start_idx + columns_per_row
                        row_data = columns[start_idx:end_idx]
                        
                        if len(row_data) >= 12:
                            # Mapear columnas según el ejemplo del usuario
                            identificador = row_data[0].get('Value', '') if isinstance(row_data[0], dict) else str(row_data[0])
                            tipo = row_data[1].get('Value', '') if isinstance(row_data[1], dict) else str(row_data[1])
                            rep_licitadora = row_data[2].get('Value', '') if isinstance(row_data[2], dict) else str(row_data[2])
                            rep_destino = row_data[4].get('Value', '') if isinstance(row_data[4], dict) else str(row_data[4])
                            fecha = row_data[6].get('Value', '') if isinstance(row_data[6], dict) else str(row_data[6])
                            hora = row_data[7].get('Value', '') if isinstance(row_data[7], dict) else str(row_data[7])
                            estado = row_data[9].get('Value', '') if isinstance(row_data[9], dict) else str(row_data[9])
                            motivo = row_data[10].get('Value', '') if isinstance(row_data[10], dict) else str(row_data[10])
                            
                            page_licitaciones_data.append({
                                'Identificador': identificador,
                                'Tipo': tipo,
                                'Repartición licitadora': rep_licitadora,
                                'Repartición destino': rep_destino,
                                'Fecha': fecha,
                                'Hora': hora,
                                'Estado': estado,
                                'Motivo del llamado': motivo
                            })
                    
                # Método 2: Usar los objetos numerados (Props) si existen
                if not page_licitaciones_data and response_json:
                    for key in response_json:
                        if key.isdigit():
                            props = response_json[key].get('Props', [])
                            if props and len(props) > 10:
                                # Extraer datos de Props según el formato del ejemplo
                                # vLICID, vLICDSCAMP, vCUCNOM, etc.
                                licitacion = {}
                                for prop in props:
                                    if isinstance(prop, list) and len(prop) > 0:
                                        prop_name = prop[0] if isinstance(prop[0], str) else ''
                                        prop_value = prop[1] if len(prop) > 1 else ''
                                        
                                        if 'LICID' in prop_name:
                                            licitacion['Identificador'] = prop_value
                                        elif 'LICDSCAMP' in prop_name:
                                            if 'Tipo' not in licitacion:
                                                licitacion['Tipo'] = prop_value
                                        elif 'CUCNOMBRE' in prop_name:
                                            if 'Repartición licitadora' not in licitacion:
                                                licitacion['Repartición licitadora'] = prop_value
                                        elif 'REPDSU' in prop_name:
                                            licitacion['Repartición destino'] = prop_value
                                        elif 'LICAFCHAPE' in prop_name:
                                            licitacion['Fecha'] = prop_value
                                        elif 'LICAHORAPE' in prop_name:
                                            licitacion['Hora'] = prop_value
                                        elif 'ESTADO' in prop_name:
                                            licitacion['Estado'] = prop_value
                                        elif 'LICADSC' in prop_name:
                                            licitacion['Motivo del llamado'] = prop_value
                                
                                if len(licitacion) >= 5:  # Al menos 5 campos
                                    page_licitaciones_data.append(licitacion)
            
            # Agregar datos de esta página al total (solo hasta el máximo) - UNA SOLA VEZ al final
            # Evitar duplicados verificando identificadores existentes
            if page_licitaciones_data and len(page_licitaciones_data) > 0:
                remaining = max_records - len(all_licitaciones_data)
                if remaining > 0:
                    # Obtener identificadores ya existentes para evitar duplicados
                    existing_identifiers = {item.get('Identificador') for item in all_licitaciones_data if item.get('Identificador')}
                    
                    # Filtrar duplicados antes de agregar
                    to_add = []
                    for item in page_licitaciones_data:
                        if len(to_add) >= remaining:
                            break
                        identificador = item.get('Identificador')
                        if identificador and identificador not in existing_identifiers:
                            to_add.append(item)
                            existing_identifiers.add(identificador)  # Agregar al set para evitar duplicados en la misma página
                    
                    if len(to_add) < len(page_licitaciones_data):
                        duplicates_found = len(page_licitaciones_data) - len(to_add)
                        print(f"ADVERTENCIA: Se encontraron {duplicates_found} duplicados en la página {page_num} (se omitieron)")
                    
                    all_licitaciones_data.extend(to_add)
                    print(f"Se agregaron {len(to_add)} licitaciones de la página {page_num} (total: {len(all_licitaciones_data)})")
                else:
                    print(f"Ya se alcanzó el máximo de {max_records} registros")
            
            # Verificar si hay más páginas
            # Si no hay datos en esta página, terminamos
            if not page_licitaciones_data:
                print(f"No se encontraron datos en la página {page_num}, finalizando paginación")
                break
            
            # Si ya alcanzamos el máximo de registros, terminamos
            if len(all_licitaciones_data) >= max_records:
                print(f"Se alcanzó el máximo de {max_records} registros, finalizando paginación")
                break
            
            # Verificar si hay más páginas (buscar LICITACIONES_nEOF en GXState o en la respuesta)
            # Si la página tiene menos registros que el tamaño de página, probablemente es la última
            if len(page_licitaciones_data) < page_size:
                print(f"Página {page_num} tiene menos de {page_size} registros, finalizando paginación")
                break
            
            # Avanzar a la siguiente página
            first_record += page_size
            page_num += 1
            
            # Pequeña pausa entre páginas para no sobrecargar el servidor
            time.sleep(0.5)
        
        # Verificar que obtuvimos datos
        if not all_licitaciones_data:
            raise Exception("No se encontraron licitaciones en ninguna página")
        
        print(f"Total de licitaciones extraídas: {len(all_licitaciones_data)} de {page_num - 1} página(s)")
        
        if len(all_licitaciones_data) < max_records:
            print(f"ADVERTENCIA: Solo se obtuvieron {len(all_licitaciones_data)} registros de {max_records} solicitados")
        
        # Crear DataFrame
        df = pd.DataFrame(all_licitaciones_data)
        
        print(f"DataFrame creado con {len(df)} filas antes de procesamiento")
        print(f"Total de registros en all_licitaciones_data: {len(all_licitaciones_data)}")
        
        # Asegurar que todas las columnas esperadas existan
        expected_columns = [
            'Identificador',
            'Tipo',
            'Repartición licitadora',
            'Repartición destino',
            'Fecha',
            'Hora',
            'Estado',
            'Motivo del llamado'
        ]
        
        # Columnas internas (para uso interno, no se muestran en la UI)
        internal_columns = ['_ejercicio', '_numero', '_tipo_lic', '_cuc']
        
        for col in expected_columns:
            if col not in df.columns:
                df[col] = ''
        
        # Asegurar que las columnas internas existan (si no están, agregarlas vacías)
        for col in internal_columns:
            if col not in df.columns:
                df[col] = ''
        
        # Reordenar columnas (primero las esperadas, luego las internas)
        all_columns = expected_columns + internal_columns
        # Solo incluir columnas que existen en el DataFrame
        df_columns = [col for col in all_columns if col in df.columns]
        # Agregar cualquier otra columna que pueda existir (como 'Categoría')
        other_columns = [col for col in df.columns if col not in df_columns]
        df = df[df_columns + other_columns]
        
        # Eliminar duplicados basándose solo en el Identificador (no en todas las columnas)
        print(f"DataFrame antes de drop_duplicates: {len(df)} filas")
        if 'Identificador' in df.columns:
            # Mostrar identificadores duplicados para depuración
            duplicates = df[df.duplicated(subset=['Identificador'], keep=False)]
            if len(duplicates) > 0:
                print(f"ADVERTENCIA: Se encontraron {len(duplicates)} registros duplicados (manteniendo el primero):")
                dup_identifiers = duplicates['Identificador'].value_counts()
                print(f"Identificadores duplicados: {dup_identifiers.to_dict()}")
            
            # Usar solo 'Identificador' para identificar duplicados
            df = df.drop_duplicates(subset=['Identificador'], keep='first').reset_index(drop=True)
            print(f"DataFrame después de drop_duplicates (por Identificador): {len(df)} filas")
        else:
            # Fallback: usar todas las columnas si no hay Identificador
            df = df.drop_duplicates().reset_index(drop=True)
            print(f"DataFrame después de drop_duplicates (todas las columnas): {len(df)} filas")
        
        print(f"[DEBUG scraper] DataFrame final que se retorna tiene {len(df)} registros")
        return df
        
    except Exception as e:
        raise Exception(f"Error al obtener datos: {str(e)}")


if __name__ == "__main__":
    # Prueba del scraper
    try:
        print("Obteniendo datos de comprasapps.mendoza.gov.ar...")
        df = get_licitaciones_mendoza_data()
        print(f"\nSe encontraron {len(df)} licitaciones")
        print("\nPrimeras filas:")
        print(df.head())
        print("\nColumnas:")
        print(df.columns.tolist())
    except Exception as e:
        print(f"Error: {e}")

