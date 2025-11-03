"""
Aplicación con UI para mostrar licitaciones de comprar.mendoza.gov.ar
"""
import tkinter as tk
from tkinter import ttk, messagebox
import threading
import time
import pandas as pd
from scraper import get_licitaciones_data
from scraper_mendoza import get_licitaciones_mendoza_data
from categorizer import add_categories_to_dataframe
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
import matplotlib
import webbrowser
matplotlib.use('TkAgg')


class LicitacionesApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Scraper de Licitaciones - Mendoza")
        self.root.geometry("1600x800")
        
        # DataFrames para almacenar datos de ambas fuentes
        self.df_comprar = None  # Datos de COMPR.AR
        self.df_mendoza = None  # Datos de mendoza.gov.ar
        self.df = None  # DataFrame activo actual
        self.df_filtered = None  # DataFrame filtrado por categoría
        self.current_filter = None  # Categoría actualmente filtrada
        self.viewstate_data = {}  # Almacenar ViewState para hacer POSTs
        self.base_url_comprar = "https://comprar.mendoza.gov.ar/Compras.aspx?qs=W1HXHGHtH10="
        self.base_url_mendoza = "https://comprasapps.mendoza.gov.ar/compras/portal/ComprasPublicas.do"
        self.current_source = "comprar"  # Fuente actual: "comprar" o "mendoza"
        
        # Paginación de la tabla (solo para mendoza.gov.ar)
        self.records_per_page = 50  # Registros por página en la tabla
        self.current_page_mendoza = 1
        
        # Variables para rastrear doble clic en gráficas
        self.last_click_time = 0
        self.last_click_category = None
        
        # Estilo
        self.setup_styles()
        
        # Frame principal con padding mejorado
        main_frame = ttk.Frame(root, padding="15")
        main_frame.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        
        # Configurar grid
        root.columnconfigure(0, weight=1)
        root.rowconfigure(0, weight=1)
        main_frame.columnconfigure(0, weight=1)
        main_frame.rowconfigure(2, weight=1)
        
        # Título
        title_label = ttk.Label(
            main_frame, 
            text="🚀 Scrapper de Licitaciones",
            style='Title.TLabel'
        )
        title_label.grid(row=0, column=0, pady=(0, 15))
        
        # Frame para botones
        button_frame = ttk.Frame(main_frame)
        button_frame.grid(row=1, column=0, sticky=(tk.W, tk.E), pady=(0, 10))
        
        # Botón para actualizar datos
        self.refresh_btn = ttk.Button(
            button_frame,
            text="🔄 Actualizar Datos",
            command=self.update_data_threaded,
            style='Action.TButton'
        )
        self.refresh_btn.pack(side=tk.LEFT, padx=(0, 15))
        
        # Botón para categorizar
        self.categorize_btn = ttk.Button(
            button_frame,
            text="🤖 Categorizar con IA",
            command=self.categorize_threaded,
            style='Action.TButton',
            state='disabled'
        )
        self.categorize_btn.pack(side=tk.LEFT, padx=(0, 15))
        
        # Botón para mostrar todos los registros
        self.show_all_btn = ttk.Button(
            button_frame,
            text="📋 Mostrar Todos",
            command=self.show_all_records,
            style='Action.TButton',
            state='disabled'
        )
        self.show_all_btn.pack(side=tk.LEFT, padx=(0, 15))
        
        # Label de estado
        self.status_label = ttk.Label(
            button_frame,
            text="Presione 'Actualizar Datos' para comenzar",
            font=('Segoe UI', 9),
            foreground='#7fff7f'
        )
        self.status_label.pack(side=tk.LEFT, padx=(20, 10))
        
        # Spinner/Loader (inicialmente oculto)
        self.loader_frame = ttk.Frame(button_frame)
        
        self.loader_canvas = tk.Canvas(
            self.loader_frame,
            width=20,
            height=20,
            bg='#2b2b2b',
            highlightthickness=0
        )
        self.loader_canvas.pack()
        
        # Variables para animación del loader
        self.loader_angle = 0
        self.loader_animation_running = False
        
        # Notebook principal para fuentes de datos (COMPR.AR y mendoza.gov.ar)
        self.source_notebook = ttk.Notebook(main_frame)
        self.source_notebook.grid(row=2, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        
        # ========== PESTAÑA COMPR.AR ==========
        comprar_frame = ttk.Frame(self.source_notebook, padding="5")
        self.source_notebook.add(comprar_frame, text="🏛️ COMPR.AR")
        comprar_frame.columnconfigure(0, weight=1)
        comprar_frame.rowconfigure(0, weight=1)
        
        # Notebook interno para tabla y gráficas de COMPR.AR
        self.notebook_comprar = ttk.Notebook(comprar_frame)
        self.notebook_comprar.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        
        # Pestaña de tabla COMPR.AR
        table_frame_comprar = ttk.Frame(self.notebook_comprar, padding="10")
        self.notebook_comprar.add(table_frame_comprar, text="📊 Tabla de Datos")
        table_frame_comprar.columnconfigure(0, weight=1)
        table_frame_comprar.rowconfigure(0, weight=1)
        
        # ========== PESTAÑA mendoza.gov.ar ==========
        mendoza_frame = ttk.Frame(self.source_notebook, padding="5")
        self.source_notebook.add(mendoza_frame, text="🌐 mendoza.gov.ar")
        mendoza_frame.columnconfigure(0, weight=1)
        mendoza_frame.rowconfigure(0, weight=1)
        
        # Notebook interno para tabla y gráficas de mendoza.gov.ar
        self.notebook_mendoza = ttk.Notebook(mendoza_frame)
        self.notebook_mendoza.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        
        # Pestaña de tabla mendoza.gov.ar
        table_frame_mendoza = ttk.Frame(self.notebook_mendoza, padding="10")
        self.notebook_mendoza.add(table_frame_mendoza, text="📊 Tabla de Datos")
        table_frame_mendoza.columnconfigure(0, weight=1)
        table_frame_mendoza.rowconfigure(0, weight=1)
        
        # Usar el frame de COMPR.AR como principal inicialmente
        table_frame = table_frame_comprar
        
        # ========== TABLA COMPR.AR ==========
        columns_comprar = [
            'Número de Proceso',
            'Nombre descriptivo de Proceso',
            'Tipo de Proceso',
            'Fecha de Apertura',
            'Estado',
            'Unidad Ejecutora',
            'Servicio Administrativo Financiero'
        ]
        
        # Scrollbars COMPR.AR
        v_scrollbar_comprar = ttk.Scrollbar(table_frame_comprar, orient=tk.VERTICAL)
        h_scrollbar_comprar = ttk.Scrollbar(table_frame_comprar, orient=tk.HORIZONTAL)
        
        # Treeview COMPR.AR
        self.tree_comprar = ttk.Treeview(
            table_frame_comprar,
            columns=columns_comprar,
            show='headings',
            yscrollcommand=v_scrollbar_comprar.set,
            xscrollcommand=h_scrollbar_comprar.set
        )
        
        # Configurar scrollbars COMPR.AR
        v_scrollbar_comprar.config(command=self.tree_comprar.yview)
        h_scrollbar_comprar.config(command=self.tree_comprar.xview)
        
        # Configurar columnas COMPR.AR
        self.tree_comprar.column('Número de Proceso', width=150, anchor=tk.W)
        self.tree_comprar.column('Nombre descriptivo de Proceso', width=300, anchor=tk.W)
        self.tree_comprar.column('Tipo de Proceso', width=150, anchor=tk.W)
        self.tree_comprar.column('Fecha de Apertura', width=150, anchor=tk.W)
        self.tree_comprar.column('Estado', width=100, anchor=tk.W)
        self.tree_comprar.column('Unidad Ejecutora', width=200, anchor=tk.W)
        self.tree_comprar.column('Servicio Administrativo Financiero', width=250, anchor=tk.W)
        
        # Headings COMPR.AR
        for col in columns_comprar:
            self.tree_comprar.heading(col, text=col, anchor=tk.W)
        
        # Hacer clickeable la columna "Número de Proceso" COMPR.AR
        self.tree_comprar.bind('<Double-1>', lambda e: self.on_cell_double_click(e, 'comprar'))
        
        # Cambiar cursor cuando está sobre "Número de Proceso"
        self.tree_comprar.bind('<Motion>', lambda e: self.on_tree_motion(e, 'comprar'))
        self.tree_comprar.bind('<Leave>', lambda e: self.on_tree_leave(e, 'comprar'))
        
        # Grid de tabla y scrollbars COMPR.AR
        self.tree_comprar.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        v_scrollbar_comprar.grid(row=0, column=1, sticky=(tk.N, tk.S))
        h_scrollbar_comprar.grid(row=1, column=0, sticky=(tk.W, tk.E))
        
        # ========== TABLA mendoza.gov.ar ==========
        columns_mendoza = [
            'Identificador',
            'Tipo',
            'Repartición licitadora',
            'Repartición destino',
            'Fecha',
            'Hora',
            'Estado',
            'Motivo del llamado'
        ]
        
        # Scrollbars mendoza.gov.ar
        v_scrollbar_mendoza = ttk.Scrollbar(table_frame_mendoza, orient=tk.VERTICAL)
        h_scrollbar_mendoza = ttk.Scrollbar(table_frame_mendoza, orient=tk.HORIZONTAL)
        
        # Treeview mendoza.gov.ar
        self.tree_mendoza = ttk.Treeview(
            table_frame_mendoza,
            columns=columns_mendoza,
            show='headings',
            yscrollcommand=v_scrollbar_mendoza.set,
            xscrollcommand=h_scrollbar_mendoza.set
        )
        
        # Configurar scrollbars mendoza.gov.ar
        v_scrollbar_mendoza.config(command=self.tree_mendoza.yview)
        h_scrollbar_mendoza.config(command=self.tree_mendoza.xview)
        
        # Configurar columnas mendoza.gov.ar
        self.tree_mendoza.column('Identificador', width=150, anchor=tk.W)
        self.tree_mendoza.column('Tipo', width=150, anchor=tk.W)
        self.tree_mendoza.column('Repartición licitadora', width=200, anchor=tk.W)
        self.tree_mendoza.column('Repartición destino', width=200, anchor=tk.W)
        self.tree_mendoza.column('Fecha', width=120, anchor=tk.W)
        self.tree_mendoza.column('Hora', width=100, anchor=tk.W)
        self.tree_mendoza.column('Estado', width=100, anchor=tk.W)
        self.tree_mendoza.column('Motivo del llamado', width=300, anchor=tk.W)
        
        # Headings mendoza.gov.ar
        for col in columns_mendoza:
            self.tree_mendoza.heading(col, text=col, anchor=tk.W)
        
        # Hacer clickeable la columna "Identificador" mendoza.gov.ar
        self.tree_mendoza.bind('<Double-1>', lambda e: self.on_cell_double_click(e, 'mendoza'))
        
        # Cambiar cursor cuando está sobre "Identificador"
        self.tree_mendoza.bind('<Motion>', lambda e: self.on_tree_motion(e, 'mendoza'))
        self.tree_mendoza.bind('<Leave>', lambda e: self.on_tree_leave(e, 'mendoza'))
        
        # Grid de tabla y scrollbars mendoza.gov.ar
        self.tree_mendoza.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        v_scrollbar_mendoza.grid(row=0, column=1, sticky=(tk.N, tk.S))
        h_scrollbar_mendoza.grid(row=1, column=0, sticky=(tk.W, tk.E))
        
        # Controles de paginación mendoza.gov.ar
        pagination_frame_mendoza = ttk.Frame(table_frame_mendoza)
        pagination_frame_mendoza.grid(row=2, column=0, columnspan=2, pady=(10, 0), sticky=(tk.W, tk.E))
        
        self.page_label_mendoza = ttk.Label(pagination_frame_mendoza, text="Página 1 de 1", font=('Segoe UI', 9))
        self.page_label_mendoza.pack(side=tk.LEFT, padx=(0, 20))
        
        self.prev_btn_mendoza = ttk.Button(
            pagination_frame_mendoza,
            text="◀ Anterior",
            command=lambda: self.change_page(-1, "mendoza"),
            state='disabled'
        )
        self.prev_btn_mendoza.pack(side=tk.LEFT, padx=(0, 10))
        
        self.next_btn_mendoza = ttk.Button(
            pagination_frame_mendoza,
            text="Siguiente ▶",
            command=lambda: self.change_page(1, "mendoza"),
            state='disabled'
        )
        self.next_btn_mendoza.pack(side=tk.LEFT)
        
        # Tabla activa inicial (COMPR.AR)
        self.tree = self.tree_comprar
        
        # Configurar callback cuando cambia la pestaña de fuente
        self.source_notebook.bind('<<NotebookTabChanged>>', self.on_source_tab_changed)
        
        # Pestaña de gráficas COMPR.AR
        self.charts_frame_comprar = ttk.Frame(self.notebook_comprar, padding="10")
        self.notebook_comprar.add(self.charts_frame_comprar, text="📈 Gráficas")
        self.charts_frame_comprar.columnconfigure(0, weight=1)
        self.charts_frame_comprar.rowconfigure(0, weight=1)
        
        # Pestaña de gráficas mendoza.gov.ar
        self.charts_frame_mendoza = ttk.Frame(self.notebook_mendoza, padding="10")
        self.notebook_mendoza.add(self.charts_frame_mendoza, text="📈 Gráficas")
        self.charts_frame_mendoza.columnconfigure(0, weight=1)
        self.charts_frame_mendoza.rowconfigure(0, weight=1)
        
        # Referencias a gráficas activas
        self.chart_canvas = None
        self.chart_canvas_comprar = None
        self.chart_canvas_mendoza = None
        
        # Referencias a notebooks y tablas activas
        self.notebook = self.notebook_comprar  # Notebook activo actual
        self.tree_comprar = self.tree  # Guardar referencia
        
        # Info label
        self.info_label = ttk.Label(
            main_frame,
            text="Total de licitaciones: 0",
            font=('Segoe UI', 9),
            foreground='#7fff7f'
        )
        self.info_label.grid(row=3, column=0, pady=(10, 0))
        
    def setup_styles(self):
        """Configurar estilos modernos de la UI"""
        style = ttk.Style()
        
        # Intentar usar tema más moderno, si no está disponible usar 'clam'
        try:
            style.theme_use('vista')  # Tema más moderno en Windows
        except:
            style.theme_use('clam')
        
        # Configuración de colores modernos (paleta verde tecnológica)
        bg_color = '#1a2e1a'  # Fondo oscuro verdoso
        fg_color = '#1a5f1a'  # Verde oscuro
        accent_color = '#7fff7f'  # Verde claro brillante
        button_color = '#0d4f0d'  # Botón verde oscuro
        button_hover = '#228b22'  # Botón hover verde medio
        text_color = '#eeeeee'  # Texto claro
        border_color = '#7fff7f'  # Borde verde claro
        
        # Configurar estilos para botones
        style.configure('Action.TButton',
                       font=('Segoe UI', 10, 'bold'),
                       background=button_color,
                       foreground='#000000',  # Texto negro
                       borderwidth=1,
                       relief='flat',
                       padding=10)
        
        style.map('Action.TButton',
                 background=[('active', button_hover),
                            ('pressed', accent_color)],
                 foreground=[('active', '#000000'),  # Mantener negro en hover
                            ('pressed', '#000000')])  # Mantener negro al presionar
        
        # Estilo para botón normal
        style.configure('TButton',
                       font=('Segoe UI', 9),
                       background=button_color,
                       foreground='#000000',  # Texto negro
                       borderwidth=1,
                       relief='flat',
                       padding=8)
        
        style.map('TButton',
                 background=[('active', button_hover)],
                 foreground=[('active', '#000000')])  # Mantener negro en hover
        
        # Estilo para labels
        style.configure('TLabel',
                       font=('Segoe UI', 9),
                       background=bg_color,
                       foreground=text_color)
        
        # Estilo para labels de título
        style.configure('Title.TLabel',
                       font=('Segoe UI', 16, 'bold'),
                       background=bg_color,
                       foreground='#ffffff')  # Texto blanco
        
        # Estilo para frames
        style.configure('TFrame',
                       background=bg_color)
        
        # Estilo para notebook (pestañas)
        style.configure('TNotebook',
                       background=bg_color,
                       borderwidth=0)
        
        style.configure('TNotebook.Tab',
                       font=('Segoe UI', 10, 'bold'),
                       background=fg_color,
                       foreground='#666666',  # Gris cuando no está seleccionado
                       padding=[20, 10],
                       borderwidth=0)
        
        style.map('TNotebook.Tab',
                 background=[('selected', button_hover),
                            ('active', button_color)],
                 foreground=[('selected', '#000000'),  # Negro cuando está seleccionado
                            ('active', '#666666')])  # Gris cuando está activo pero no seleccionado
        
        # Estilo para Treeview (tabla)
        style.configure('Treeview',
                       font=('Segoe UI', 9),
                       background='#0f1a0f',
                       foreground=text_color,
                       fieldbackground='#0f1a0f',
                       borderwidth=1,
                       relief='flat')
        
        style.configure('Treeview.Heading',
                       font=('Segoe UI', 9, 'bold'),
                       background=accent_color,  # Fondo verde claro
                       foreground='#000000',  # Texto negro
                       borderwidth=1,
                       relief='flat')
        
        style.map('Treeview.Heading',
                 background=[('active', accent_color),
                           ('selected', accent_color)],
                 foreground=[('active', '#000000'),
                           ('selected', '#000000')])
        
        style.map('Treeview',
                 background=[('selected', accent_color)],
                 foreground=[('selected', bg_color)])
        
        # Configurar color de fondo para la ventana principal
        self.root.configure(bg=bg_color)
    
    def update_status(self, message):
        """Actualizar mensaje de estado"""
        self.status_label.config(text=message)
        self.root.update_idletasks()
    
    def show_loader(self):
        """Mostrar spinner de carga"""
        self.loader_frame.pack(side=tk.LEFT)
        self.loader_animation_running = True
        self.animate_loader()
    
    def hide_loader(self):
        """Ocultar spinner de carga"""
        self.loader_animation_running = False
        self.loader_frame.pack_forget()
        if self.loader_arc:
            self.loader_canvas.delete(self.loader_arc)
            self.loader_arc = None
    
    def animate_loader(self):
        """Animar el spinner de carga"""
        if not self.loader_animation_running:
            return
        
        # Limpiar canvas
        self.loader_canvas.delete("all")
        
        # Dibujar arco giratorio
        size = 16
        padding = 2
        self.loader_canvas.create_arc(
            padding, padding, size + padding, size + padding,
            start=self.loader_angle,
            extent=270,
            outline='#4CAF50',
            width=2,
            style='arc',
            tags="loader"
        )
        
        # Actualizar ángulo
        self.loader_angle = (self.loader_angle + 10) % 360
        
        # Programar siguiente frame
        self.root.after(50, self.animate_loader)
    
    def update_data_threaded(self):
        """Actualizar datos en un hilo separado para no bloquear la UI"""
        self.refresh_btn.config(state='disabled')
        
        # Determinar qué fuente actualizar según la pestaña activa
        current_tab = self.source_notebook.index(self.source_notebook.select())
        source = "mendoza" if current_tab == 1 else "comprar"
        
        source_name = "mendoza.gov.ar" if source == "mendoza" else "COMPR.AR"
        self.update_status(f"Obteniendo datos de {source_name}... Por favor espere...")
        self.info_label.config(text="")
        
        # Mostrar loader
        self.root.after(0, self.show_loader)
        
        # Limpiar tabla correspondiente
        tree = self.tree_mendoza if source == "mendoza" else self.tree_comprar
        for item in tree.get_children():
            tree.delete(item)
        
        thread = threading.Thread(target=self.fetch_and_display_data, args=(source,))
        thread.daemon = True
        thread.start()
    
    def on_source_tab_changed(self, event):
        """Manejar cambio de pestaña de fuente de datos"""
        current_tab = self.source_notebook.index(self.source_notebook.select())
        source = "mendoza" if current_tab == 1 else "comprar"
        self.current_source = source
        
        # Actualizar referencias
        self.notebook = self.notebook_mendoza if source == "mendoza" else self.notebook_comprar
        self.tree = self.tree_mendoza if source == "mendoza" else self.tree_comprar
        
        # Actualizar DataFrame activo
        self.df = self.df_mendoza if source == "mendoza" else self.df_comprar
        
        # Limpiar filtros al cambiar de fuente
        self.df_filtered = None
        self.current_filter = None
        
        # Mostrar datos si existen
        if self.df is not None and len(self.df) > 0:
            self.display_data(self.df, is_initial_load=False)
        else:
            # Limpiar tabla
            for item in self.tree.get_children():
                self.tree.delete(item)
            self.info_label.config(text="Presione 'Actualizar Datos' para cargar información")
    
    def fetch_and_display_data(self, source="comprar"):
        """Obtener datos y mostrarlos en la tabla"""
        try:
            # Obtener datos según la fuente
            if source == "mendoza":
                df = get_licitaciones_mendoza_data()
                print(f"[DEBUG] fetch_and_display_data: DataFrame recibido del scraper tiene {len(df)} registros")
                viewstate_data = {}
            else:
                # COMPR.AR
                result = get_licitaciones_data()
                # Si retorna tupla (DataFrame, viewstate_data)
                if isinstance(result, tuple):
                    df, viewstate_data = result
                    self.viewstate_data = viewstate_data
                else:
                    df = result
                    viewstate_data = {}
                    self.viewstate_data = {}
            
            # Guardar en el DataFrame correspondiente
            if source == "mendoza":
                self.df_mendoza = df
                print(f"[DEBUG] fetch_and_display_data: Guardado df_mendoza con {len(df)} registros")
            else:
                self.df_comprar = df
                print(f"[DEBUG] fetch_and_display_data: Guardado df_comprar con {len(df)} registros")
            
            # Actualizar UI en el hilo principal (marcar como carga inicial)
            self.root.after(0, lambda: self.hide_loader())
            self.root.after(0, lambda: self.display_data(df, is_initial_load=True, source=source))
            self.root.after(0, lambda: self.refresh_btn.config(state='normal'))
            self.root.after(0, lambda: self.update_status(f"Datos obtenidos exitosamente ({len(df)} registros)"))
            
        except Exception as e:
            error_msg = f"Error al obtener datos de {source}: {str(e)}"
            self.root.after(0, lambda: self.hide_loader())
            self.root.after(0, lambda: messagebox.showerror("Error", error_msg))
            self.root.after(0, lambda: self.update_status("Error al obtener datos"))
            self.root.after(0, lambda: self.refresh_btn.config(state='normal'))
    
    def display_data(self, df, is_initial_load=False, source=None):
        """Mostrar datos en la tabla"""
        try:
            # Determinar fuente si no se proporciona
            if source is None:
                source = self.current_source
            
            # Obtener la tabla correcta según la fuente
            tree = self.tree_mendoza if source == "mendoza" else self.tree_comprar
            
            # Si es carga inicial, guardar como DataFrame principal
            if is_initial_load:
                if source == "mendoza":
                    self.df_mendoza = df.copy()
                    self.df = self.df_mendoza
                    print(f"[DEBUG] display_data: Carga inicial - df_mendoza tiene {len(self.df_mendoza)} registros")
                    self.current_page_mendoza = 1  # Resetear a página 1
                else:
                    self.df_comprar = df.copy()
                    self.df = self.df_comprar
                    print(f"[DEBUG] display_data: Carga inicial - df_comprar tiene {len(self.df_comprar)} registros")
                self.current_filter = None
                self.df_filtered = None
            
            # Usar DataFrame filtrado si existe, sino el completo
            # IMPORTANTE: Asegurarse de que las columnas internas se mantengan
            if self.df_filtered is not None:
                display_df = self.df_filtered.copy()
            elif self.df is not None:
                display_df = self.df.copy()
            elif df is not None:
                display_df = df.copy()
            else:
                display_df = None
            
            if display_df is None:
                return
            
            # Limpiar tabla
            for item in tree.get_children():
                tree.delete(item)
            
            # Determinar columnas a mostrar según la fuente
            if source == "mendoza":
                display_columns = [
                    'Identificador',
                    'Tipo',
                    'Repartición licitadora',
                    'Repartición destino',
                    'Fecha',
                    'Hora',
                    'Estado',
                    'Motivo del llamado'
                ]
            else:
                display_columns = [
                    'Número de Proceso',
                    'Nombre descriptivo de Proceso',
                    'Tipo de Proceso',
                    'Fecha de Apertura',
                    'Estado',
                    'Unidad Ejecutora',
                    'Servicio Administrativo Financiero'
                ]
            
            # Si hay categoría, agregarla a las columnas
            if 'Categoría' in display_df.columns:
                if 'Categoría' not in display_columns:
                    display_columns.append('Categoría')
                # Actualizar columnas del treeview
                if 'Categoría' not in tree['columns']:
                    tree['columns'] = tuple(list(tree['columns']) + ['Categoría'])
                    tree.column('Categoría', width=200, anchor=tk.W)
                    tree.heading('Categoría', text='Categoría', anchor=tk.W)
            
            # Paginación: calcular qué registros mostrar (solo para mendoza.gov.ar)
            if source == "mendoza":
                total_records = len(display_df)
                current_page = self.current_page_mendoza
                records_per_page = self.records_per_page
                
                total_pages = (total_records + records_per_page - 1) // records_per_page if total_records > 0 else 1
                start_idx = (current_page - 1) * records_per_page
                end_idx = min(start_idx + records_per_page, total_records)
                
                # Actualizar controles de paginación
                self.update_pagination_controls(source, current_page, total_pages)
                
                # Insertar solo los datos de la página actual
                page_df = display_df.iloc[start_idx:end_idx]
            else:
                # COMPR.AR: mostrar todos los registros
                page_df = display_df
                total_pages = 1
                current_page = 1
                total_records = len(display_df)
                start_idx = 0
                end_idx = len(display_df)
            
            # Insertar datos
            for idx, row in page_df.iterrows():
                values = []
                for col in display_columns:
                    if col in display_df.columns:
                        value = str(row[col]) if pd.notna(row[col]) else ''
                        # Limitar longitud para mejor visualización
                        if len(value) > 100:
                            value = value[:97] + '...'
                        values.append(value)
                    else:
                        values.append('')
                
                # Obtener el identificador (primera columna)
                identificador = values[0] if values else ''
                
                # Obtener el link_id y número de página si existen (solo para COMPR.AR)
                link_id = None
                page_number = None
                if source == "comprar":
                    if '_process_link_id' in display_df.columns:
                        link_id = display_df.loc[idx, '_process_link_id']
                    if '_page_number' in display_df.columns:
                        page_number = display_df.loc[idx, '_page_number']
                    
                    # Crear tag con link_id y número de página separados por "|"
                    if link_id and page_number:
                        tag_value = f"{link_id}|{page_number}"
                    elif link_id:
                        tag_value = link_id
                    else:
                        tag_value = ''
                else:
                    # Para mendoza.gov.ar, guardar identificador en el tag
                    tag_value = identificador if identificador else ''
                
                # Insertar con el tag correspondiente
                item_id = tree.insert('', 'end', values=values, tags=(tag_value,))
            
            # Actualizar información
            total_count = len(self.df) if self.df is not None else len(df)
            display_count = len(display_df)
            
            categoria_info = ""
            if self.df is not None and 'Categoría' in self.df.columns:
                categoria_count = self.df['Categoría'].value_counts().to_dict()
                categoria_info = f" | Categorías: {len(categoria_count)}"
            
            # Actualizar información con paginación (solo para mendoza.gov.ar)
            if source == "mendoza" and total_pages > 1:
                page_info = f" (Página {current_page} de {total_pages}, mostrando {end_idx - start_idx} de {total_records})"
            else:
                page_info = ""
            
            if self.current_filter:
                self.info_label.config(text=f"Mostrando {display_count} de {total_count} licitaciones | Filtro: {self.current_filter}{categoria_info}{page_info}")
            else:
                self.info_label.config(text=f"Total de licitaciones: {display_count}{categoria_info}{page_info}")
            
            if not is_initial_load:
                if source == "mendoza" and total_pages > 1:
                    self.update_status(f"Tabla actualizada - Página {current_page} de {total_pages}")
                else:
                    self.update_status("Tabla actualizada")
            
            # Habilitar botón de categorizar si hay datos y no está categorizado
            if self.df is not None and len(self.df) > 0:
                if 'Categoría' not in self.df.columns:
                    self.categorize_btn.config(state='normal')
                else:
                    self.categorize_btn.config(state='disabled')
            
            # Si hay categorías en el DataFrame completo, actualizar gráficas (siempre con todos los datos)
            if is_initial_load and self.df is not None and 'Categoría' in self.df.columns:
                print(f"[DEBUG] display_data: Llamando update_charts con {len(self.df)} registros")
                self.update_charts(source=source)
            
            # Actualizar estado del botón "Mostrar Todos"
            if self.current_filter is not None:
                self.show_all_btn.config(state='normal')
            else:
                self.show_all_btn.config(state='disabled')
            
        except Exception as e:
            messagebox.showerror("Error", f"Error al mostrar datos: {str(e)}")
            self.update_status("Error al mostrar datos")
        finally:
            if is_initial_load:
                self.refresh_btn.config(state='normal')
    
    def categorize_threaded(self):
        """Categorizar datos en un hilo separado"""
        if self.df is None or len(self.df) == 0:
            messagebox.showwarning("Advertencia", "No hay datos para categorizar. Primero actualice los datos.")
            return
        
        self.categorize_btn.config(state='disabled')
        self.refresh_btn.config(state='disabled')
        self.update_status("Categorizando con IA... Esto puede tardar unos minutos...")
        
        thread = threading.Thread(target=self.categorize_data)
        thread.daemon = True
        thread.start()
    
    def categorize_data(self):
        """Categorizar los datos usando IA"""
        try:
            # Determinar la fuente actual
            source = self.current_source
            
            # Determinar qué columna usar para categorizar según la fuente
            if source == "mendoza":
                column_name = "Motivo del llamado"
            else:
                column_name = "Nombre descriptivo de Proceso"
            
            # Categorizar el DataFrame completo
            print(f"[DEBUG] categorize_data: DataFrame antes de categorizar tiene {len(self.df)} registros")
            df_categorized = add_categories_to_dataframe(self.df.copy(), column_name=column_name)
            print(f"[DEBUG] categorize_data: DataFrame después de categorizar tiene {len(df_categorized)} registros")
            
            # Actualizar el DataFrame principal con categorías según la fuente
            if source == "mendoza":
                self.df_mendoza = df_categorized
                self.df = self.df_mendoza
                print(f"[DEBUG] categorize_data: Actualizado df_mendoza con {len(self.df_mendoza)} registros")
            else:
                self.df_comprar = df_categorized
                self.df = self.df_comprar
                print(f"[DEBUG] categorize_data: Actualizado df_comprar con {len(self.df_comprar)} registros")
            
            # Limpiar filtros al categorizar
            self.df_filtered = None
            self.current_filter = None
            
            # Actualizar UI en el hilo principal (marcar como carga inicial para actualizar gráficas)
            self.root.after(0, lambda: self.display_data(df_categorized, is_initial_load=True, source=source))
            self.root.after(0, lambda: self.update_status("Categorización completada"))
            
        except Exception as e:
            error_msg = f"Error al categorizar: {str(e)}"
            self.root.after(0, lambda: messagebox.showerror("Error", error_msg))
            self.root.after(0, lambda: self.update_status("Error al categorizar"))
            self.root.after(0, lambda: self.categorize_btn.config(state='normal'))
            self.root.after(0, lambda: self.refresh_btn.config(state='normal'))
    
    def update_charts(self, source=None):
        """Actualizar gráficas con datos categorizados (siempre muestra todas las categorías)"""
        if source is None:
            source = self.current_source
        
        # Obtener el DataFrame correcto según la fuente
        if source == "mendoza":
            df_to_use = self.df_mendoza
        else:
            df_to_use = self.df_comprar
        
        if df_to_use is None or 'Categoría' not in df_to_use.columns:
            print(f"[DEBUG] update_charts: No hay datos para graficar (df_to_use es None o no tiene 'Categoría')")
            return
        
        try:
            # Obtener el frame de gráficas correcto
            charts_frame = self.charts_frame_mendoza if source == "mendoza" else self.charts_frame_comprar
            chart_canvas_ref = self.chart_canvas_mendoza if source == "mendoza" else self.chart_canvas_comprar
            
            # Limpiar gráfica anterior
            if chart_canvas_ref:
                chart_canvas_ref.get_tk_widget().destroy()
            
            # Resetear variables de estado de doble clic
            self.last_click_time = 0
            self.last_click_category = None
            
            # Contar categorías del DataFrame completo (no filtrado)
            print(f"[DEBUG] update_charts: df_to_use tiene {len(df_to_use)} registros")
            print(f"[DEBUG] update_charts: Columnas disponibles: {list(df_to_use.columns)}")
            if 'Categoría' in df_to_use.columns:
                print(f"[DEBUG] update_charts: Registros con categoría: {df_to_use['Categoría'].notna().sum()}")
            categoria_counts = df_to_use['Categoría'].value_counts()
            print(f"[DEBUG] update_charts: Total de categorías encontradas: {len(categoria_counts)}")
            print(f"[DEBUG] update_charts: Suma total de registros en categorías: {categoria_counts.sum()}")
            
            # Crear figura con fondo blanco y colores originales
            fig, ax1 = plt.subplots(1, 1, figsize=(12, 6), facecolor='white')
            fig.suptitle('Análisis de Categorías de Licitaciones (Doble clic para filtrar)', 
                        fontsize=14, fontweight='bold', y=0.98)
            
            # Gráfico de barras interactivo con colores originales
            colors = plt.cm.Set3(range(len(categoria_counts)))
            bars = ax1.bar(range(len(categoria_counts)), categoria_counts.values, color=colors)
            
            # Configurar estilo del gráfico (estilo original con fondo blanco)
            ax1.set_xlabel('Categoría', fontweight='bold', fontsize=11)
            ax1.set_ylabel('Cantidad', fontweight='bold', fontsize=11)
            ax1.set_title('Cantidad por Categoría - Doble clic en una barra para filtrar', 
                         fontweight='bold', fontsize=12, pad=20)
            ax1.set_xticks(range(len(categoria_counts)))
            ax1.set_xticklabels(categoria_counts.index, rotation=45, ha='right', fontsize=9)
            ax1.grid(axis='y', alpha=0.3)
            
            # Guardar información de las barras para la interacción
            self.bar_categories = list(categoria_counts.index)
            self.bar_indices = list(range(len(categoria_counts)))
            
            # Agregar valores en las barras
            for bar in bars:
                height = bar.get_height()
                ax1.text(bar.get_x() + bar.get_width()/2., height,
                        f'{int(height)}',
                        ha='center', va='bottom', fontweight='bold')
            
            # Conectar evento de clic (detección de doble clic manual)
            def on_click(event):
                # Validar que el evento sea válido
                if event.inaxes != ax1 or event.button != 1:  # Solo botón izquierdo
                    return
                
                # Validar que xdata y ydata existan
                if event.xdata is None or event.ydata is None:
                    return
                
                current_time = time.time()
                
                # Verificar si el clic está dentro de alguna barra
                clicked_bar = None
                clicked_categoria = None
                
                for i, (bar, categoria) in enumerate(zip(bars, self.bar_categories)):
                    # Obtener las coordenadas de la barra
                    bar_x = bar.get_x()
                    bar_width = bar.get_width()
                    bar_y = bar.get_y()
                    bar_height = bar.get_height()
                    
                    # Verificar si el clic está dentro de la barra (con un pequeño margen de tolerancia)
                    tolerance = 0.1  # Margen de tolerancia para clics cerca del borde
                    if (bar_x - tolerance <= event.xdata <= bar_x + bar_width + tolerance and
                        bar_y - tolerance <= event.ydata <= bar_y + bar_height + tolerance):
                        clicked_bar = bar
                        clicked_categoria = categoria
                        break
                
                # Si se hizo clic en una barra
                if clicked_categoria:
                    # Detectar doble clic (dos clics en la misma barra dentro de 0.6 segundos)
                    if (current_time - self.last_click_time < 0.6 and 
                        self.last_click_category == clicked_categoria):
                        # Es un doble clic - filtrar por esta categoría
                        print(f"[DEBUG] Doble clic detectado en categoría: {clicked_categoria}")
                        self.filter_by_category(clicked_categoria)
                        self.last_click_time = 0
                        self.last_click_category = None
                    else:
                        # Primer clic, guardar para posible doble clic
                        self.last_click_time = current_time
                        self.last_click_category = clicked_categoria
                        print(f"[DEBUG] Primer clic en categoría: {clicked_categoria}")
                else:
                    # Si no se hizo clic en ninguna barra, resetear el contador
                    self.last_click_time = 0
                    self.last_click_category = None
            
            # Conectar el evento de clic
            fig.canvas.mpl_connect('button_press_event', on_click)
            
            plt.tight_layout()
            
            # Integrar con tkinter
            chart_canvas = FigureCanvasTkAgg(fig, charts_frame)
            chart_canvas.draw()
            chart_canvas.get_tk_widget().grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
            
            # Guardar referencia
            if source == "mendoza":
                self.chart_canvas_mendoza = chart_canvas
            else:
                self.chart_canvas_comprar = chart_canvas
            
        except Exception as e:
            print(f"Error al crear gráficas: {str(e)}")
    
    def filter_by_category(self, categoria: str):
        """Filtrar la tabla por una categoría específica"""
        if self.df is None or 'Categoría' not in self.df.columns:
            return
        
        try:
            # Filtrar DataFrame (mantener self.df intacto)
            # IMPORTANTE: .copy() mantiene todas las columnas, incluyendo las internas (_ejercicio, etc.)
            self.df_filtered = self.df[self.df['Categoría'] == categoria].copy()
            self.current_filter = categoria
            
            # Actualizar tabla (sin cambiar self.df)
            self.display_data(None, is_initial_load=False)
            
            # Cambiar a pestaña de tabla del notebook correcto
            source = self.current_source
            notebook = self.notebook_mendoza if source == "mendoza" else self.notebook_comprar
            notebook.select(0)
            
            # Mostrar mensaje
            self.update_status(f"Filtrado por categoría: {categoria} ({len(self.df_filtered)} licitaciones)")
            
        except Exception as e:
            messagebox.showerror("Error", f"Error al filtrar: {str(e)}")
    
    def update_pagination_controls(self, source, current_page, total_pages):
        """Actualizar los controles de paginación (solo para mendoza.gov.ar)"""
        if source == "mendoza":
            self.page_label_mendoza.config(text=f"Página {current_page} de {total_pages}")
            self.prev_btn_mendoza.config(state='normal' if current_page > 1 else 'disabled')
            self.next_btn_mendoza.config(state='normal' if current_page < total_pages else 'disabled')
    
    def change_page(self, direction, source):
        """Cambiar de página en la tabla (solo para mendoza.gov.ar)"""
        if source == "mendoza":
            self.current_page_mendoza += direction
            if self.current_page_mendoza < 1:
                self.current_page_mendoza = 1
            
            # Actualizar la tabla con la nueva página
            if self.df_mendoza is not None:
                self.display_data(self.df_mendoza, is_initial_load=False, source="mendoza")
    
    def show_all_records(self):
        """Mostrar todos los registros sin filtro"""
        if self.df is None:
            return
        
        # Limpiar filtros (mantener self.df intacto)
        self.current_filter = None
        self.df_filtered = None
        
        # Actualizar tabla con todos los datos (sin cambiar self.df)
        self.display_data(None, is_initial_load=False)
        
        # Mostrar mensaje
        self.update_status("Mostrando todas las licitaciones")
    
    def on_tree_motion(self, event, source="comprar"):
        """Cambiar cursor cuando está sobre la primera columna (Número de Proceso o Identificador)"""
        # Obtener la tabla correcta
        tree = self.tree_mendoza if source == "mendoza" else self.tree_comprar
        
        # Obtener la columna donde está el mouse
        try:
            column = tree.identify_column(event.x)
            # Verificar si es la primera columna (#1)
            if column == '#1':
                tree.config(cursor='hand2')
            else:
                tree.config(cursor='')
        except:
            tree.config(cursor='')
    
    def on_tree_leave(self, event, source="comprar"):
        """Restaurar cursor cuando el mouse sale de la tabla"""
        # Obtener la tabla correcta
        tree = self.tree_mendoza if source == "mendoza" else self.tree_comprar
        tree.config(cursor='')
    
    def on_cell_double_click(self, event, source="comprar"):
        """Manejar doble clic en una celda de la tabla"""
        # Obtener la tabla correcta
        tree = self.tree_mendoza if source == "mendoza" else self.tree_comprar
        
        # Obtener el item y región donde se hizo clic
        item = tree.identify_row(event.y)
        if not item:
            return
        
        # Obtener la columna donde se hizo clic (identify_column solo toma x)
        region = tree.identify_region(event.x, event.y)
        if region == "cell":
            column = tree.identify_column(event.x)  # Solo necesita x
            
            # Verificar si es la primera columna (Número de Proceso o Identificador)
            if column == '#1':
                # Obtener los valores de la fila
                values = tree.item(item, 'values')
                if not values:
                    return
                
                identificador = values[0] if values else None
                if not identificador:
                    return
                
                # Abrir detalles según la fuente
                if source == "comprar":
                    # Obtener el link_id y número de página de los tags del item
                    tags = tree.item(item, 'tags')
                    tag_value = tags[0] if tags and len(tags) > 0 and tags[0] else None
                    
                    if tag_value:
                        # El tag tiene formato "link_id|page_number"
                        if '|' in tag_value:
                            link_id, page_number_str = tag_value.split('|', 1)
                            page_number = int(page_number_str) if page_number_str.isdigit() else 1
                        else:
                            link_id = tag_value
                            page_number = 1
                        
                        # Abrir el detalle del proceso
                        self.open_process_detail(link_id, identificador, page_number)
                    else:
                        messagebox.showinfo("Info", f"Proceso: {identificador}\n\nNo se encontró el link para este proceso. Intente actualizar los datos.")
                else:
                    # Para mendoza.gov.ar, primero hacer POST para activar el detalle, luego GET
                    # Buscar los datos adicionales en el DataFrame
                    # Usar self.df (completo) en lugar de display_df para encontrar los datos
                    if self.df is not None:
                        row_idx = None
                        grid_row_idx = 0  # Índice en el grid (0-based)
                        
                        # Buscar en el DataFrame completo
                        for idx, row in self.df.iterrows():
                            if str(row.get('Identificador', '')).strip() == str(identificador).strip():
                                row_idx = idx
                                # Calcular el índice en el grid basado en la posición en el DataFrame
                                grid_row_idx = list(self.df.index).index(idx)
                                break
                        
                        if row_idx is not None:
                            # Verificar si tiene las columnas necesarias
                            if '_ejercicio' in self.df.columns and '_numero' in self.df.columns and '_tipo_lic' in self.df.columns and '_cuc' in self.df.columns:
                                ejercicio = self.df.loc[row_idx, '_ejercicio']
                                numero = self.df.loc[row_idx, '_numero']
                                tipo_lic = self.df.loc[row_idx, '_tipo_lic']
                                cuc = self.df.loc[row_idx, '_cuc']
                                
                                # Limpiar valores (quitar espacios y convertir a string)
                                ejercicio = str(ejercicio).strip() if pd.notna(ejercicio) else ''
                                numero = str(numero).strip() if pd.notna(numero) else ''
                                tipo_lic = str(tipo_lic).strip() if pd.notna(tipo_lic) else ''
                                cuc = str(cuc).strip() if pd.notna(cuc) else ''
                                
                                if ejercicio and numero and tipo_lic and cuc:
                                    # Abrir detalle usando POST primero, luego GET
                                    self.open_mendoza_detail(ejercicio, cuc, tipo_lic, numero, identificador, grid_row_idx)
                                else:
                                    messagebox.showinfo("Info", f"Identificador: {identificador}\n\nDatos incompletos:\nEjercicio: {ejercicio}\nNúmero: {numero}\nTipo: {tipo_lic}\nCUC: {cuc}")
                            else:
                                # Si no tiene las columnas, intentar extraer desde el identificador
                                # Formato: "50/2025-612" -> ejercicio=2025, numero=50, cuc=612
                                try:
                                    import re
                                    match = re.match(r'(\d+)/(\d+)-(\d+)', str(identificador))
                                    if match:
                                        numero_match, ejercicio_match, cuc_match = match.groups()
                                        # Tipo por defecto: 4 (Licitación pública) o 1 (Compra Directa)
                                        tipo_lic_default = '4'  # Intentar con 4 primero
                                        self.open_mendoza_detail(ejercicio_match, cuc_match, tipo_lic_default, numero_match, identificador, grid_row_idx)
                                    else:
                                        messagebox.showinfo("Info", f"Identificador: {identificador}\n\nNo se pudieron extraer los datos del identificador.")
                                except Exception as e:
                                    messagebox.showerror("Error", f"Error al procesar identificador: {str(e)}")
                        else:
                            messagebox.showinfo("Info", f"Identificador: {identificador}\n\nNo se encontró la licitación en los datos.")
                    else:
                        messagebox.showinfo("Info", f"Identificador: {identificador}\n\nNo hay datos disponibles. Intente actualizar los datos.")
    
    def open_mendoza_detail(self, ejercicio, cuc, tipo_lic, numero, identificador, grid_row_idx=0):
        """Abrir el detalle de una licitación de mendoza.gov.ar construyendo la URL directamente"""
        try:
            def open_detail_thread():
                try:
                    import re
                    
                    # Copiar valores de los parámetros a variables locales
                    ejercicio_val = ejercicio
                    cuc_val = cuc
                    tipo_lic_val = tipo_lic
                    numero_val = numero
                    
                    # Validar y limpiar valores
                    ejercicio_val = str(ejercicio_val).strip() if ejercicio_val not in [None, '', 'None'] else ''
                    numero_val = str(numero_val).strip() if numero_val not in [None, '', 'None'] else ''
                    tipo_lic_val = str(tipo_lic_val).strip() if tipo_lic_val not in [None, '', 'None'] else ''
                    cuc_val = str(cuc_val).strip() if cuc_val not in [None, '', 'None'] else ''
                    
                    # Detectar valores inválidos (como "/  /" o espacios)
                    def is_invalid_value(val):
                        if not val:
                            return True
                        val_clean = val.strip()
                        # Si contiene solo espacios, barras, o caracteres no numéricos relevantes
                        if val_clean in ['/  /', '/ /', '//', '']:
                            return True
                        # Si no es numérico cuando debería serlo
                        if not val_clean.replace('.', '').replace('-', '').isdigit():
                            # Permitir solo si es un número válido
                            return not val_clean.isdigit()
                        return False
                    
                    # Extraer siempre desde el identificador si algún valor está vacío o inválido
                    # Formato: "50/2025-612" -> numero=50, ejercicio=2025, cuc=612
                    if is_invalid_value(ejercicio_val) or is_invalid_value(numero_val) or is_invalid_value(cuc_val):
                        match = re.match(r'(\d+)/(\d+)-(\d+)', str(identificador))
                        if match:
                            num_match, ejer_match, cuc_match = match.groups()
                            # Siempre usar los valores del identificador si están disponibles
                            numero_val = num_match
                            ejercicio_val = ejer_match
                            cuc_val = cuc_match
                            if not tipo_lic_val or is_invalid_value(tipo_lic_val):
                                tipo_lic_val = '4'  # Default: Licitación pública
                        else:
                            raise Exception(f"No se pudo parsear el identificador: {identificador}")
                    
                    # Validar que todos los valores estén presentes
                    if not ejercicio_val or not numero_val or not cuc_val or not tipo_lic_val:
                        raise Exception(f"Datos incompletos para construir la URL:\nEjercicio: {ejercicio_val}\nNúmero: {numero_val}\nCUC: {cuc_val}\nTipo: {tipo_lic_val}")
                    
                    # Construir la URL directamente con los datos validados
                    # Formato: https://comprasapps.mendoza.gov.ar/Compras/servlet/hli00048?ejercicio,cuc,tipo_lic,numero,gxPopupLevel%3D0%3B
                    # Ejemplo: https://comprasapps.mendoza.gov.ar/Compras/servlet/hli00048?2025,508,4,145,gxPopupLevel%3D0%3B
                    detail_url = f"https://comprasapps.mendoza.gov.ar/Compras/servlet/hli00048?{ejercicio_val},{cuc_val},{tipo_lic_val},{numero_val},gxPopupLevel%3D0%3B"
                    
                    print(f"Abriendo detalle de licitación {identificador} en navegador: {detail_url}")
                    
                    # Abrir directamente en el navegador con GET (no necesita token ni POST)
                    webbrowser.open(detail_url)
                    self.root.after(0, lambda: self.update_status(f"Abriendo detalle de licitación: {identificador}"))
                        
                except Exception as e:
                    import traceback
                    error_msg = f"No se pudo abrir el detalle de la licitación:\n{str(e)}\n\nTraceback:\n{traceback.format_exc()}"
                    print(error_msg)
                    self.root.after(0, lambda: messagebox.showerror("Error", f"No se pudo abrir el detalle de la licitación:\n{str(e)}"))
                    self.root.after(0, lambda: self.update_status("Error al abrir el detalle"))
            
            # Ejecutar en un hilo separado
            thread = threading.Thread(target=open_detail_thread)
            thread.daemon = True
            thread.start()
            
        except Exception as e:
            messagebox.showerror("Error", f"No se pudo abrir el detalle de la licitación:\n{str(e)}")
            self.update_status("Error al abrir el detalle")
    
    def open_process_detail(self, link_id, numero_proceso, page_number=1):
        """Abrir el detalle del proceso en el navegador usando Selenium"""
        try:
            # Usar Selenium para mantener sesión y cookies
            from selenium import webdriver
            from selenium.webdriver.chrome.service import Service
            from selenium.webdriver.chrome.options import Options
            from selenium.webdriver.common.by import By
            from selenium.webdriver.support.ui import WebDriverWait
            from selenium.webdriver.support import expected_conditions as EC
            from webdriver_manager.chrome import ChromeDriverManager
            
            def open_detail_thread():
                driver = None
                try:
                    # Configurar Chrome (sin headless para ver el navegador)
                    chrome_options = Options()
                    chrome_options.add_argument('user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36')
                    
                    service = Service(ChromeDriverManager().install())
                    driver = webdriver.Chrome(service=service, options=chrome_options)
                    
                    # Cargar la página inicial (siempre COMPR.AR para abrir detalles)
                    driver.get(self.base_url_comprar)
                    
                    # Esperar a que cargue
                    wait = WebDriverWait(driver, 20)
                    wait.until(EC.presence_of_element_located((By.TAG_NAME, "table")))
                    time.sleep(2)
                    
                    # Siempre navegar a la página correcta (incluso si es página 1, asegurarse de que estamos en ella)
                    print(f"Proceso {numero_proceso} está en la página {page_number}")
                    
                    # Si el proceso está en una página diferente a la primera, navegar a esa página
                    if page_number > 1:
                        print(f"Navegando a la página {page_number} para encontrar el proceso {numero_proceso}")
                        navigation_success = False
                        
                        try:
                            # Primero intentar usar JavaScript para hacer postback (más confiable)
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
                            result = driver.execute_script(postback_script, page_number)
                            if result:
                                # Esperar a que cargue la nueva página
                                time.sleep(3)
                                # Esperar específicamente a que la tabla se actualice
                                wait.until(EC.presence_of_element_located((By.ID, "ctl00_CPH1_GridListaPliegosAperturaProxima")))
                                time.sleep(2)
                                # Verificar que estamos en la página correcta buscando el número de proceso
                                try:
                                    # Intentar encontrar el proceso en la página actual
                                    test_element = driver.find_element(By.XPATH, 
                                        f"//table[@id='ctl00_CPH1_GridListaPliegosAperturaProxima']//a[text()='{numero_proceso}']")
                                    navigation_success = True
                                    print(f"Navegación exitosa a página {page_number} usando postback - Proceso encontrado")
                                except:
                                    # Si no se encuentra, esperar un poco más
                                    time.sleep(2)
                                    navigation_success = True
                                    print(f"Navegación exitosa a página {page_number} usando postback")
                        except Exception as e:
                            print(f"Error con postback: {str(e)}")
                        
                        # Si el postback falló, intentar hacer clic en el enlace de paginación
                        if not navigation_success:
                            try:
                                page_link = None
                                # Intentar encontrar por texto
                                try:
                                    page_link = driver.find_element(By.XPATH, f"//a[text()='{page_number}']")
                                except:
                                    # Buscar por href con Page$
                                    try:
                                        page_links = driver.find_elements(By.XPATH, f"//a[contains(@href, 'Page${page_number}')]")
                                        if page_links:
                                            page_link = page_links[0]
                                    except:
                                        pass
                                
                                if page_link:
                                    # Hacer scroll al enlace
                                    driver.execute_script("arguments[0].scrollIntoView(true);", page_link)
                                    time.sleep(0.5)
                                    page_link.click()
                                    
                                    # Esperar a que cargue la nueva página
                                    time.sleep(3)
                                    # Esperar específicamente a que la tabla se actualice
                                    wait.until(EC.presence_of_element_located((By.ID, "ctl00_CPH1_GridListaPliegosAperturaProxima")))
                                    time.sleep(2)
                                    # Verificar que estamos en la página correcta
                                    try:
                                        test_element = driver.find_element(By.XPATH, 
                                            f"//table[@id='ctl00_CPH1_GridListaPliegosAperturaProxima']//a[text()='{numero_proceso}']")
                                        navigation_success = True
                                        print(f"Navegación exitosa a página {page_number} usando clic en enlace - Proceso encontrado")
                                    except:
                                        time.sleep(2)
                                        navigation_success = True
                                        print(f"Navegación exitosa a página {page_number} usando clic en enlace")
                            except Exception as e:
                                print(f"Error con enlace de paginación: {str(e)}")
                        
                        if not navigation_success:
                            print(f"Advertencia: No se pudo navegar a la página {page_number}, intentando buscar en la página actual")
                    
                    # Buscar el link del proceso usando el número de proceso como texto
                    # Esto es más confiable que usar el ID que puede cambiar o no ser único
                    print(f"Buscando el link para el proceso {numero_proceso} en la página {page_number}")
                    link_element = None
                    max_attempts = 5
                    
                    for attempt in range(max_attempts):
                        try:
                            # Primero buscar en la tabla específica por el texto exacto
                            # Buscar dentro de la primera columna (td[1]) de la tabla
                            link_element = driver.find_element(By.XPATH, 
                                f"//table[@id='ctl00_CPH1_GridListaPliegosAperturaProxima']//tr//td[1]//a[text()='{numero_proceso}']")
                            
                            # Verificar que el texto coincide
                            link_text = link_element.text.strip()
                            if link_text == numero_proceso:
                                print(f"Link encontrado en intento {attempt + 1} con texto correcto: {link_text}")
                                break
                            else:
                                print(f"Link encontrado pero texto no coincide: '{link_text}' != '{numero_proceso}'")
                                link_element = None
                        except Exception as e:
                            if attempt == 0:
                                print(f"Intento {attempt + 1}: No se encontró el link en la tabla específica: {str(e)}")
                        
                        # Si no se encontró, intentar buscar sin especificar td[1]
                        if not link_element:
                            try:
                                link_element = driver.find_element(By.XPATH, 
                                    f"//table[@id='ctl00_CPH1_GridListaPliegosAperturaProxima']//a[text()='{numero_proceso}']")
                                link_text = link_element.text.strip()
                                if link_text == numero_proceso:
                                    print(f"Link encontrado en intento {attempt + 1} sin especificar columna")
                                    break
                                else:
                                    link_element = None
                            except:
                                pass
                        
                        # Si todavía no se encontró, intentar buscar sin especificar la tabla
                        if not link_element:
                            try:
                                link_element = driver.find_element(By.XPATH, f"//a[text()='{numero_proceso}']")
                                link_text = link_element.text.strip()
                                if link_text == numero_proceso:
                                    print(f"Link encontrado en intento {attempt + 1} sin especificar tabla")
                                    break
                                else:
                                    link_element = None
                            except:
                                pass
                        
                        # Si todavía no se encontró, intentar por ID
                        if not link_element and link_id:
                            try:
                                link_element = driver.find_element(By.ID, link_id)
                                link_text = link_element.text.strip()
                                # Verificar que el texto coincide
                                if link_text == numero_proceso:
                                    print(f"Link encontrado por ID en intento {attempt + 1}")
                                    break
                                else:
                                    print(f"Link encontrado por ID pero texto no coincide: '{link_text}' != '{numero_proceso}'")
                                    link_element = None
                            except:
                                pass
                        
                        # Si no se encontró, esperar un poco y reintentar
                        if not link_element and attempt < max_attempts - 1:
                            print(f"Esperando 1 segundo antes del intento {attempt + 2}...")
                            time.sleep(1)
                    
                    if not link_element:
                        # Listar todos los links de la tabla para debugging
                        try:
                            all_links = driver.find_elements(By.XPATH, 
                                "//table[@id='ctl00_CPH1_GridListaPliegosAperturaProxima']//a")
                            print(f"Encontrados {len(all_links)} links en la tabla:")
                            for i, link in enumerate(all_links[:5]):  # Mostrar solo los primeros 5
                                print(f"  Link {i+1}: '{link.text.strip()}'")
                        except:
                            pass
                        raise Exception(f"No se pudo encontrar el link para el proceso {numero_proceso} en la página {page_number} después de {max_attempts} intentos")
                    
                    # Verificar que el link tiene el texto correcto
                    link_text = link_element.text.strip()
                    if link_text != numero_proceso:
                        raise Exception(f"El link encontrado tiene texto '{link_text}' pero se esperaba '{numero_proceso}'")
                    
                    # Hacer scroll al elemento para asegurar que sea visible
                    driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", link_element)
                    time.sleep(0.5)
                    
                    # Hacer clic en el link
                    link_element.click()
                    print(f"Clic realizado en el proceso {numero_proceso}")
                    
                    # Esperar a que cargue la página de detalle
                    time.sleep(3)
                    
                    # Obtener la URL actual
                    current_url = driver.current_url
                    
                    # Abrir en el navegador predeterminado
                    webbrowser.open(current_url)
                    
                    # Cerrar el driver después de un momento
                    time.sleep(1)
                    driver.quit()
                    
                    self.root.after(0, lambda: self.update_status(f"Abriendo detalle del proceso: {numero_proceso}"))
                    
                except Exception as e:
                    if driver:
                        driver.quit()
                    self.root.after(0, lambda: messagebox.showerror("Error", 
                        f"No se pudo abrir el detalle del proceso:\n{str(e)}"))
                    self.root.after(0, lambda: self.update_status("Error al abrir el detalle del proceso"))
            
            # Ejecutar en un hilo separado para no bloquear la UI
            thread = threading.Thread(target=open_detail_thread)
            thread.daemon = True
            thread.start()
            
        except Exception as e:
            messagebox.showerror("Error", f"No se pudo abrir el detalle del proceso:\n{str(e)}")
            self.update_status("Error al abrir el detalle del proceso")


def main():
    root = tk.Tk()
    app = LicitacionesApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()

