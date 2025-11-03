# Licitaciones Scraper - Mendoza

Aplicación simple para hacer scraping y visualizar las licitaciones de apertura próxima del sitio web de compras públicas de Mendoza.

## Características

- Scraping automático de la tabla de licitaciones
- Interfaz gráfica simple y clara
- Visualización de datos en tabla con scroll
- Actualización de datos con un solo clic

## Requisitos

- Python 3.7 o superior
- Chrome/Chromium instalado
- ChromeDriver (se descarga automáticamente con selenium 4.6+)

## Instalación

1. Instalar las dependencias:
```bash
pip install -r requirements.txt
```

Si tienes problemas con selenium 4.6+, asegúrate de tener ChromeDriver:
- Selenium 4.6+ lo descarga automáticamente
- O puedes descargarlo manualmente desde https://chromedriver.chromium.org/

## Uso

Ejecutar la aplicación:
```bash
python app.py
```

La aplicación abrirá una ventana con:
- Un botón "Actualizar Datos" para obtener las licitaciones más recientes
- Una tabla con todas las licitaciones encontradas
- Información sobre el total de licitaciones

## Notas

- La primera carga puede tardar unos segundos mientras se carga la página
- La aplicación ejecuta Chrome en modo headless (sin ventana visible)
- Los datos se obtienen directamente del sitio web en tiempo real

