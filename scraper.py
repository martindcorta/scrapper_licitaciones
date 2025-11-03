"""
Scraper para obtener datos de licitaciones de comprar.mendoza.gov.ar
"""
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from webdriver_manager.chrome import ChromeDriverManager
from bs4 import BeautifulSoup
import time
import pandas as pd
import re


def extract_table_data(soup):
    """Extrae los datos de la tabla del HTML parseado y los links de los procesos"""
    # Buscar la tabla de licitaciones
    table = None
    
    # Intentar buscar por ID que contiene 'GridListaPliegos'
    table = soup.find('table', {'id': lambda x: x and 'GridListaPliegos' in x})
    
    if not table:
        # Buscar por el texto "Número de Proceso" en headers
        from bs4 import NavigableString
        headers_text = soup.find_all(string=lambda text: isinstance(text, NavigableString) and 'Número de Proceso' in str(text))
        if headers_text:
            # Encontrar la tabla padre
            for header in headers_text:
                parent = header.find_parent('table')
                if parent:
                    table = parent
                    break
    
    if not table:
        # Intentar buscar cualquier tabla grande con datos
        tables = soup.find_all('table')
        for t in tables:
            rows = t.find_all('tr')
            # Buscar tabla con estructura de datos (múltiples filas y columnas)
            if len(rows) > 5:
                # Verificar que tenga múltiples columnas
                first_row = rows[0] if rows else None
                if first_row and len(first_row.find_all(['th', 'td'])) >= 3:
                    table = t
                    break
    
    if not table:
        return None, []
    
    # Extraer los headers
    headers = []
    header_row = table.find('tr')
    if header_row:
        for th in header_row.find_all(['th', 'td']):
            header_text = th.get_text(strip=True)
            if header_text:
                headers.append(header_text)
    
    # Si no hay headers explícitos, usar los del HTML que vimos
    if not headers or len(headers) < 5:
        headers = [
            'Número de Proceso',
            'Nombre descriptivo de Proceso',
            'Tipo de Proceso',
            'Fecha de Apertura',
            'Estado',
            'Unidad Ejecutora',
            'Servicio Administrativo Financiero'
        ]
    
    # Extraer las filas de datos (excluir header y footer de paginación)
    rows = []
    process_links = []  # Almacenar los IDs de los links para hacer POST
    data_rows = table.find_all('tr')[1:]  # Saltar la fila de headers
    
    for row in data_rows:
        # Saltar filas de paginación
        if row.find('table') and 'Page' in row.get_text():
            continue
        
        cells = row.find_all(['td', 'th'])
        if len(cells) >= 5:  # Solo procesar filas con suficiente contenido
            row_data = []
            process_link_id = None
            
            for idx, cell in enumerate(cells):
                # Si es la primera columna (Número de Proceso), buscar el link
                if idx == 0:
                    link = cell.find('a')
                    if link and link.get('id'):
                        # Extraer el ID del link que contiene el __doPostBack
                        process_link_id = link.get('id')
                
                # Extraer texto, limpiar espacios
                text = cell.get_text(separator=' ', strip=True)
                # Limpiar múltiples espacios
                text = ' '.join(text.split())
                row_data.append(text)
            
            # Asegurar que tenga el mismo número de columnas que headers
            while len(row_data) < len(headers):
                row_data.append('')
            
            # Truncar si tiene más columnas
            row_data = row_data[:len(headers)]
            
            if any(cell.strip() for cell in row_data):  # Solo agregar si hay datos
                rows.append(row_data)
                process_links.append(process_link_id)
    
    return headers, rows, process_links


def get_total_pages(soup, driver=None):
    """Detecta el número total de páginas desde los enlaces de paginación"""
    max_page = 1
    
    # Primero intentar obtener el número de resultados del texto "Se han encontrado (X) resultados"
    try:
        page_text = soup.get_text()
        match = re.search(r'Se han encontrado\s*\((\d+)\)\s*resultados', page_text)
        if match:
            total_results = int(match.group(1))
            # Asumiendo 10 resultados por página (según lo mencionado)
            max_page = (total_results + 9) // 10  # Redondeo hacia arriba
            return max_page
    except:
        pass
    
    # Si no se encontró en el texto, buscar en los enlaces de paginación
    page_links = soup.find_all('a', href=True)
    
    for link in page_links:
        href = link.get('href', '')
        text = link.get_text(strip=True)
        
        # Buscar enlaces que contengan "Page$" en el href o en el onclick
        if 'Page$' in href:
            # Intentar extraer el número de página
            match = re.search(r'Page\$(\d+)', href)
            if match:
                page_num = int(match.group(1))
                max_page = max(max_page, page_num)
        
        # También buscar en el texto si es un número
        if text.isdigit():
            try:
                page_num = int(text)
                if 1 <= page_num <= 100:  # Rango razonable
                    max_page = max(max_page, page_num)
            except:
                pass
    
    # Si aún no se encontró y tenemos acceso al driver, buscar en el DOM
    if driver and max_page == 1:
        try:
            # Buscar todos los enlaces de paginación visibles
            pagination_links = driver.find_elements(By.XPATH, "//a[contains(@href, '__doPostBack')]")
            for link in pagination_links:
                href = link.get_attribute('href') or ''
                text = link.text.strip()
                
                # Buscar Page$ en href
                match = re.search(r'Page\$(\d+)', href)
                if match:
                    page_num = int(match.group(1))
                    max_page = max(max_page, page_num)
                
                # También verificar si el texto es un número
                if text.isdigit():
                    try:
                        page_num = int(text)
                        if 1 < page_num <= 100:
                            max_page = max(max_page, page_num)
                    except:
                        pass
        except:
            pass
    
    return max_page


def get_licitaciones_data():
    """
    Extrae los datos de la tabla de licitaciones de apertura próxima
    Incluye todas las páginas usando paginación
    """
    url = "https://comprar.mendoza.gov.ar/Compras.aspx?qs=W1HXHGHtH10="
    
    # Configurar Chrome options
    chrome_options = Options()
    chrome_options.add_argument('--headless')  # Ejecutar sin ventana
    chrome_options.add_argument('--no-sandbox')
    chrome_options.add_argument('--disable-dev-shm-usage')
    chrome_options.add_argument('--disable-gpu')
    chrome_options.add_argument('user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36')
    
    driver = None
    all_rows = []
    all_process_links = []  # Almacenar todos los links de procesos
    all_page_numbers = []  # Almacenar en qué página está cada proceso
    headers = None
    viewstate_data = {}  # Almacenar ViewState y otros campos del formulario
    
    try:
        # Inicializar el driver usando webdriver_manager para manejar ChromeDriver automáticamente
        service = Service(ChromeDriverManager().install())
        driver = webdriver.Chrome(service=service, options=chrome_options)
        driver.get(url)
        
        # Esperar a que la tabla se cargue
        wait = WebDriverWait(driver, 20)
        wait.until(EC.presence_of_element_located((By.TAG_NAME, "table")))
        
        # Dar un tiempo adicional para que se renderice completamente
        time.sleep(3)
        
        # Obtener el HTML de la primera página
        html = driver.page_source
        soup = BeautifulSoup(html, 'html.parser')
        
        # Extraer ViewState y otros campos del formulario
        viewstate = soup.find('input', {'name': '__VIEWSTATE'})
        viewstategen = soup.find('input', {'name': '__VIEWSTATEGENERATOR'})
        eventvalidation = soup.find('input', {'name': '__EVENTVALIDATION'})
        
        if viewstate:
            viewstate_data['__VIEWSTATE'] = viewstate.get('value', '')
        if viewstategen:
            viewstate_data['__VIEWSTATEGENERATOR'] = viewstategen.get('value', '')
        if eventvalidation:
            viewstate_data['__EVENTVALIDATION'] = eventvalidation.get('value', '')
        
        # Extraer headers, datos y links de la primera página
        headers, rows_page1, links_page1 = extract_table_data(soup)
        if not headers:
            raise Exception("No se pudo encontrar la tabla de licitaciones")
        
        all_rows.extend(rows_page1)
        all_process_links.extend(links_page1)
        all_page_numbers.extend([1] * len(rows_page1))  # Todas las filas de la página 1
        print(f"Página 1: {len(rows_page1)} filas obtenidas")
        
        # Detectar número total de páginas
        total_pages = get_total_pages(soup, driver)
        
        print(f"Detectadas {total_pages} página(s) en total")
        
        # Si hay más páginas, navegar por ellas usando postbacks
        if total_pages > 1:
            for page_num in range(2, total_pages + 1):
                try:
                    # Hacer postback directamente usando JavaScript
                    # Parámetros según la información proporcionada:
                    # ScriptManager: ctl00$ScriptManager1
                    # UpdatePanel: ctl00$CPH1$ctl03|ctl00$CPH1$GridListaPliegosAperturaProxima
                    # __EVENTTARGET: ctl00$CPH1$GridListaPliegosAperturaProxima
                    # __EVENTARGUMENT: Page$N
                    
                    postback_script = """
                    if (typeof __doPostBack !== 'undefined') {
                        var eventTarget = 'ctl00$CPH1$GridListaPliegosAperturaProxima';
                        var eventArgument = 'Page$' + arguments[0];
                        __doPostBack(eventTarget, eventArgument);
                        return true;
                    } else {
                        return false;
                    }
                    """
                    
                    result = driver.execute_script(postback_script, page_num)
                    if not result:
                        raise Exception("__doPostBack no está disponible")
                    
                    # Esperar a que la nueva página cargue
                    time.sleep(2)
                    wait.until(EC.presence_of_element_located((By.TAG_NAME, "table")))
                    time.sleep(1)  # Tiempo adicional para que se complete el postback
                    
                    # Extraer datos de la nueva página
                    html = driver.page_source
                    soup = BeautifulSoup(html, 'html.parser')
                    _, rows, links = extract_table_data(soup)
                    all_rows.extend(rows)
                    all_process_links.extend(links)
                    all_page_numbers.extend([page_num] * len(rows))  # Todas las filas de esta página
                    
                    print(f"Página {page_num}/{total_pages}: {len(rows)} filas obtenidas")
                        
                except Exception as e:
                    print(f"Error al obtener página {page_num}: {str(e)}")
                    # Intentar método alternativo: buscar y hacer clic en el enlace
                    try:
                        page_link = None
                        # Buscar enlace por texto
                        try:
                            page_link = driver.find_element(By.XPATH, f"//a[text()='{page_num}']")
                        except:
                            # Buscar por href
                            try:
                                page_links = driver.find_elements(By.XPATH, f"//a[contains(@href, 'Page${page_num}')]")
                                if page_links:
                                    page_link = page_links[0]
                            except:
                                pass
                        
                        if page_link:
                            driver.execute_script("arguments[0].scrollIntoView(true);", page_link)
                            time.sleep(0.5)
                            page_link.click()
                            time.sleep(2)
                            wait.until(EC.presence_of_element_located((By.TAG_NAME, "table")))
                            html = driver.page_source
                            soup = BeautifulSoup(html, 'html.parser')
                            _, rows, links = extract_table_data(soup)
                            all_rows.extend(rows)
                            all_process_links.extend(links)
                            all_page_numbers.extend([page_num] * len(rows))  # Todas las filas de esta página
                            print(f"Página {page_num}/{total_pages}: {len(rows)} filas obtenidas (método alternativo)")
                        else:
                            print(f"Advertencia: No se pudo acceder a la página {page_num}")
                            break
                    except Exception as e2:
                        print(f"Error con método alternativo en página {page_num}: {str(e2)}")
                        break
        
        # Crear DataFrame con todos los datos
        if all_rows:
            df = pd.DataFrame(all_rows, columns=headers[:len(all_rows[0])] if all_rows else headers)
            # Eliminar duplicados por si acaso
            df = df.drop_duplicates().reset_index(drop=True)
            
            # Agregar columna con los IDs de los links y números de página
            while len(all_process_links) < len(df):
                all_process_links.append(None)
            while len(all_page_numbers) < len(df):
                all_page_numbers.append(1)  # Default a página 1
            
            df['_process_link_id'] = all_process_links[:len(df)]
            df['_page_number'] = all_page_numbers[:len(df)]
            
            # Retornar también el ViewState para hacer POSTs
            return df, viewstate_data
        else:
            raise Exception("No se encontraron datos en la tabla")
            
    except Exception as e:
        raise Exception(f"Error al obtener datos: {str(e)}")
    finally:
        if driver:
            driver.quit()


if __name__ == "__main__":
    # Prueba del scraper
    try:
        print("Obteniendo datos...")
        df = get_licitaciones_data()
        print(f"\nSe encontraron {len(df)} licitaciones")
        print("\nPrimeras filas:")
        print(df.head())
    except Exception as e:
        print(f"Error: {e}")

