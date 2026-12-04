from pathlib import Path
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel
from codigo_consola.modelos import GestorEstudiantes, GestorGrupos
from codigo_consola.agente import consultar_gemini_async

BASE = Path(__file__).resolve().parent
app = FastAPI(title='StudyGroup')
app.mount('/static', StaticFiles(directory=BASE / 'static'), name='static')
templates = Jinja2Templates(directory=BASE / 'templates')
estudiantes = GestorEstudiantes()
grupos = GestorGrupos()


@app.api_route('/', methods=['GET', 'POST'], include_in_schema=False)
async def inicio(request: Request):
    mensaje = ''
    if request.method == 'POST':
        f = await request.form()
        try:
            if f.get('accion') == 'registrar':
                estudiantes.registrar(*(f.get(c, '') for c in ['codigo', 'nombre', 'apellido', 'edad', 'ciclo', 'carrera', 'cursos']))
                mensaje = 'Estudiante registrado.'
            elif f.get('accion') == 'crear':
                grupos.crear(f.get('nombre', ''), f.get('curso', ''), f.get('horario', ''), f.get('codigo', ''))
                mensaje = 'Grupo creado correctamente.'
            elif f.get('accion') == 'unir':
                grupos.unir(f.get('grupo_id', ''), f.get('codigo', ''))
                mensaje = 'Te uniste al grupo.'
        except ValueError as error:
            mensaje = str(error)
    criterio = request.query_params.get('criterio', '').strip()
    curso = request.query_params.get('curso', '').strip()
    return templates.TemplateResponse(request=request, name='index.html', context={
        'mensaje': mensaje, 'criterio': criterio, 'curso': curso,
        'estudiantes': estudiantes.buscar_estudiantes(criterio), 'grupos': grupos.buscar_grupos(curso)})


class Consulta(BaseModel):
    pregunta: str


@app.post('/asistente')
async def asistente(datos: Consulta):
    if not datos.pregunta.strip() or len(datos.pregunta) > 500:
        return JSONResponse({'respuesta': 'Escribe una consulta de 1 a 500 caracteres.'}, status_code=400)
    try:
        return await consultar_gemini_async(datos.pregunta)
    except ValueError as error:
        return JSONResponse({'respuesta': str(error)}, status_code=400)
    except Exception as error:
        mensaje = str(error) if isinstance(error, RuntimeError) and str(error).startswith('Gemini no respondió') else 'No se pudo consultar Gemini ADK. Revisa la instalación, clave y conexión.'
        return JSONResponse({'respuesta': mensaje}, status_code=503)

