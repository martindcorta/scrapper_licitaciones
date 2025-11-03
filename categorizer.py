"""
Módulo para categorizar licitaciones usando IA (OpenAI)
"""
from openai import OpenAI
import pandas as pd
from typing import List, Dict
import json
import os


# Configurar API Key desde variable de entorno
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")


def categorize_licitacion(nombre: str, client=None) -> str:
    """
    Categoriza un nombre de licitación usando OpenAI
    
    Retorna una categoría como: 'Medicamentos', 'Equipamiento Médico', 'Servicios',
    'Limpieza', 'Tecnología', 'Mantenimiento', 'Construcción', 'Alimentos', etc.
    """
    if not nombre or pd.isna(nombre):
        return "Sin categoría"
    
    # Crear cliente si no existe
    if client is None:
        client = OpenAI(api_key=OPENAI_API_KEY)
    
    prompt = f"""Analiza el siguiente nombre de licitación y clasifícalo en UNA sola categoría. 

Categorías posibles:
- Medicamentos
- Equipamiento Médico
- Insumos Médicos
- Servicios
- Limpieza
- Tecnología/Informática
- Mantenimiento
- Construcción/Obras
- Alimentos
- Transporte
- Otros

Nombre de la licitación: "{nombre}"

Responde SOLO con el nombre de la categoría, sin explicaciones ni puntos adicionales."""

    try:
        response = client.chat.completions.create(
            model="gpt-3.5-turbo",
            messages=[
                {"role": "system", "content": "Eres un asistente experto en categorizar licitaciones públicas."},
                {"role": "user", "content": prompt}
            ],
            max_tokens=20,
            temperature=0.3
        )
        
        categoria = response.choices[0].message.content.strip()
        # Limpiar la respuesta (por si acaso incluye puntos o espacios extra)
        categoria = categoria.rstrip('.').strip()
        
        return categoria
        
    except Exception as e:
        print(f"Error al categorizar '{nombre}': {str(e)}")
        return "Sin categoría"


def categorize_batch(licitaciones: List[str], batch_size: int = 5) -> List[str]:
    """
    Categoriza múltiples licitaciones en lotes para optimizar el uso de la API
    Usa lotes más pequeños para mayor confiabilidad
    """
    client = OpenAI(api_key=OPENAI_API_KEY)
    
    categorias = []
    total_batches = (len(licitaciones) + batch_size - 1) // batch_size
    
    # Procesar en lotes para optimizar
    for i in range(0, len(licitaciones), batch_size):
        batch = licitaciones[i:i+batch_size]
        batch_num = i // batch_size + 1
        
        # Intentar primero con batch
        batch_success = False
        
        if len(batch) > 1:
            prompt = f"""Analiza los siguientes nombres de licitaciones y clasifica CADA UNO en UNA sola categoría.

Categorías posibles:
- Medicamentos
- Equipamiento Médico
- Insumos Médicos
- Servicios
- Limpieza
- Tecnología/Informática
- Mantenimiento
- Construcción/Obras
- Alimentos
- Transporte
- Otros

Licitaciones:
{chr(10).join([f"{j+1}. {nombre[:200]}" for j, nombre in enumerate(batch)])}

Responde en formato JSON con la siguiente estructura:
{{"1": "categoria1", "2": "categoria2", ...}}

Responde SOLO con el JSON, sin explicaciones ni texto adicional."""

            try:
                response = client.chat.completions.create(
                    model="gpt-3.5-turbo",
                    messages=[
                        {"role": "system", "content": "Eres un asistente experto en categorizar licitaciones públicas. Responde SOLO con JSON válido, sin explicaciones."},
                        {"role": "user", "content": prompt}
                    ],
                    max_tokens=300,
                    temperature=0.3
                )
                
                result_text = response.choices[0].message.content.strip()
                # Limpiar si tiene markdown code blocks
                if result_text.startswith("```"):
                    parts = result_text.split("```")
                    if len(parts) > 1:
                        result_text = parts[1]
                        if result_text.startswith("json"):
                            result_text = result_text[4:]
                        result_text = result_text.strip()
                
                result_json = json.loads(result_text)
                
                # Agregar categorías en orden
                batch_categorias = []
                for j, nombre in enumerate(batch):
                    key = str(j + 1)
                    if key in result_json:
                        categoria = str(result_json[key]).strip().rstrip('.').strip()
                        batch_categorias.append(categoria)
                    else:
                        batch_categorias.append(None)
                
                # Si todas las categorías fueron obtenidas, usarlas
                if all(cat is not None for cat in batch_categorias):
                    categorias.extend(batch_categorias)
                    batch_success = True
                    print(f"Lote {batch_num}/{total_batches} procesado correctamente")
                else:
                    batch_success = False
                    
            except json.JSONDecodeError as e:
                print(f"Error al parsear JSON en lote {batch_num}/{total_batches}: {str(e)}")
                batch_success = False
            except Exception as e:
                print(f"Error al procesar lote {batch_num}/{total_batches}: {str(e)}")
                batch_success = False
        
        # Si el batch falló o solo hay un elemento, categorizar individualmente
        if not batch_success or len(batch) == 1:
            for nombre in batch:
                categoria = categorize_licitacion(nombre, client)
                categorias.append(categoria)
                print(f"Procesando individual: {batch_num}/{total_batches}")
    
    return categorias


def add_categories_to_dataframe(df: pd.DataFrame, column_name: str = "Nombre descriptivo de Proceso") -> pd.DataFrame:
    """
    Agrega una columna 'Categoría' al DataFrame basándose en los nombres descriptivos
    
    Args:
        df: DataFrame con los datos
        column_name: Nombre de la columna a usar para categorizar (por defecto "Nombre descriptivo de Proceso")
    """
    if column_name not in df.columns:
        raise ValueError(f"El DataFrame debe contener la columna '{column_name}'")
    
    # Obtener nombres únicos para optimizar
    nombres = df[column_name].fillna('').astype(str).tolist()
    
    print(f"Procesando {len(nombres)} licitaciones para categorización...")
    
    # Categorizar en lotes
    categorias = categorize_batch(nombres, batch_size=10)
    
    # Agregar columna al DataFrame
    df['Categoría'] = categorias
    
    return df


if __name__ == "__main__":
    # Prueba del categorizador
    test_nombres = [
        "COMPRA DE MEDICAMENTOS",
        "SERVICIO DE LIMPIEZA",
        "ADQUISICIÓN DE COMPUTADORAS",
        "EX-2025-08523703 / FARMACIA PRODUCTOS MÉDICOS / INSUMOS/ CATETER"
    ]
    
    print("Probando categorización...")
    client = OpenAI(api_key=OPENAI_API_KEY)
    
    for nombre in test_nombres:
        categoria = categorize_licitacion(nombre, client)
        print(f"{nombre} -> {categoria}")

