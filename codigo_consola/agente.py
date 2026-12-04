import asyncio
import os
from codigo_consola.modelos import GestorEstudiantes, GestorGrupos

# Render entrega la clave como variable de entorno del servidor.
clave_gemini = os.environ.pop('GEMINI_API_KEY', '')
if not os.getenv('GOOGLE_API_KEY') and clave_gemini:
    os.environ['GOOGLE_API_KEY'] = clave_gemini
os.environ['GOOGLE_GENAI_USE_VERTEXAI'] = 'FALSE'
del clave_gemini


def buscar_estudiantes(criterio: str) -> dict:
    """Busca compañeros por curso o carrera. Devuelve perfiles sin nombres ni códigos."""
    encontrados = GestorEstudiantes().buscar_estudiantes(criterio) if criterio.strip() else []
    return {'total': len(encontrados), 'perfiles': [
        {'carrera': e.carrera, 'ciclo': e.ciclo, 'cursos': e.cursos} for e in encontrados[:10]]}


def buscar_grupos(curso: str) -> dict:
    """Busca grupos existentes por curso o nombre. Devuelve identificadores y horarios."""
    grupos = GestorGrupos().buscar_grupos(curso) if curso.strip() else []
    return {'total': len(grupos), 'grupos': [
        {k: g[k] for k in ('id', 'nombre', 'curso', 'horario')} for g in grupos[:10]]}


def preparar_grupo(nombre: str, curso: str, horario: str) -> dict:
    """Prepara un formulario de creación de grupo. No guarda nada; el usuario debe confirmar."""
    if not all(x.strip() and len(x) <= 100 for x in (nombre, curso, horario)):
        return {'error': 'Indica nombre, curso y horario válidos.'}
    return {'accion': 'crear', 'nombre': nombre, 'curso': curso, 'horario': horario}


def preparar_union(grupo_id: str) -> dict:
    """Prepara la unión a un grupo existente por ID. El usuario debe confirmar localmente."""
    for g in GestorGrupos().buscar_grupos(''):
        if g['id'] == grupo_id.strip():
            return {'accion': 'unir', 'grupo_id': g['id'], 'nombre': g['nombre'], 'curso': g['curso']}
    return {'error': 'No existe ese grupo.'}


async def consultar_gemini_async(pregunta):
    clave = os.getenv('GOOGLE_API_KEY', '')
    if not clave or clave == 'TU_CLAVE_AQUI':
        raise ValueError('La clave de Gemini no está configurada en el servidor.')
    from google.adk.agents import Agent
    from google.adk.runners import InMemoryRunner
    from google.adk.agents.run_config import RunConfig
    from google.genai import types

    modelos = list(dict.fromkeys([os.getenv('GEMINI_MODEL') or 'gemini-3.1-flash-lite', 'gemini-3.5-flash-lite']))
    for i, modelo in enumerate(modelos):
        llamadas, resultados = [], []
        respuesta = ''
        agente = Agent(name='studygroup', model=modelo,
            instruction='Eres el asistente de StudyGroup. Responde en español. Usa las herramientas para consultar datos reales. '
                        'No inventes coincidencias. Para crear un grupo usa preparar_grupo cuando tengas nombre, curso y horario. '
                        'Para unirse usa preparar_union con un ID real (busca antes si es necesario). '
                        'Estas herramientas solo preparan formularios, nunca guardan. Indica que falta confirmar localmente. '
                        'No solicites ni repitas códigos de estudiante ni datos personales. '
                        'Si faltan datos, solicita una consulta completa. Limita tus respuestas al proyecto.',
            tools=[buscar_estudiantes, buscar_grupos, preparar_grupo, preparar_union])
        runner = InMemoryRunner(agent=agente, app_name='studygroup')
        try:
            sesion = await runner.session_service.create_session(app_name='studygroup', user_id='usuario')
            mensaje = types.Content(role='user', parts=[types.Part.from_text(text=pregunta)])
            async for evento in runner.run_async(user_id='usuario', session_id=sesion.id,
                    new_message=mensaje, run_config=RunConfig(max_llm_calls=8)):
                if evento.error_code:
                    raise RuntimeError(str(evento.error_code))
                for llamada in evento.get_function_calls():
                    llamadas.append(f'{llamada.name}({", ".join(str(v) for v in (llamada.args or {}).values())})')
                for salida in evento.get_function_responses():
                    if isinstance(salida.response, dict):
                        resultados.append(salida.response)
                if evento.is_final_response() and evento.content:
                    respuesta = ' '.join(p.text for p in evento.content.parts or [] if p.text and not p.thought)
            if not respuesta:
                raise RuntimeError('Sin respuesta final')
            return {'respuesta': respuesta, 'herramientas': llamadas, 'resultados': resultados, 'modelo': modelo}
        except Exception as error:
            codigo = getattr(error, 'code', None) or getattr(error, 'status_code', None)
            estado = str(getattr(error, 'status', '')) + ' ' + str(error)
            temporal = str(codigo) in ('404', '429', '500', '502', '503', '504') or any(x in estado.upper() for x in ('UNAVAILABLE', 'RESOURCE_EXHAUSTED', 'NOT_FOUND', '503', '429', '404'))
            print(f'Gemini ADK: {modelo} | {type(error).__name__} | HTTP {codigo or "desconocido"}')
            if temporal and i + 1 < len(modelos):
                await asyncio.sleep(1)
                continue
            raise RuntimeError(f'Gemini no respondió ({codigo or type(error).__name__}). Revisa modelo, cuota, clave y conexión.') from None

