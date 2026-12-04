import csv
import unicodedata
from pathlib import Path

BASE = Path(__file__).resolve().parent
ESTUDIANTES = BASE / 'estudiantes.csv'
GRUPOS = BASE / 'grupos.csv'
CAMPOS = ['tipo', 'codigo', 'nombre', 'apellido', 'edad', 'ciclo', 'carrera', 'cursos', 'modalidad_pref']
CAMPOS_GRUPO = ['id', 'nombre', 'curso', 'horario', 'integrantes']


def normalizar(texto):
    return ''.join(c for c in unicodedata.normalize('NFD', texto.lower().strip())
                   if unicodedata.category(c) != 'Mn')


def leer_csv(archivo):
    with open(archivo, encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


def guardar_csv(archivo, campos, filas):
    with open(archivo, 'w', encoding='utf-8', newline='') as f:
        escritor = csv.DictWriter(f, fieldnames=campos)
        escritor.writeheader()
        escritor.writerows(filas)


class Persona:
    def __init__(self, nombre, apellido, edad):
        self.nombre = nombre
        self.apellido = apellido
        self.edad = edad


class Estudiante(Persona):
    def __init__(self, fila):
        super().__init__(fila['nombre'], fila['apellido'], int(fila['edad']))
        self.codigo = fila['codigo']
        self.ciclo = int(fila['ciclo'])
        self.carrera = fila['carrera']
        self.cursos = [c.strip() for c in fila['cursos'].split(';') if c.strip()]

    def obtener_informacion(self):
        return f'{self.nombre} | {self.carrera} | Ciclo {self.ciclo} | {", ".join(self.cursos)}'


class EstudianteCC(Estudiante):
    def __init__(self, fila):
        super().__init__(fila)
        self.modalidad_pref = int(fila['modalidad_pref'])


class GestorEstudiantes:
    def listar(self):
        return [EstudianteCC(f) if f['tipo'] == 'CC' else Estudiante(f) for f in leer_csv(ESTUDIANTES)]

    def buscar_estudiantes(self, criterio):
        criterio = normalizar(criterio)
        return [e for e in self.listar() if criterio in normalizar(' '.join(
            [e.codigo, e.nombre, e.apellido, e.carrera] + e.cursos))]

    def registrar(self, codigo, nombre, apellido, edad, ciclo, carrera, cursos):
        codigo, nombre, apellido, carrera, cursos = [x.strip() for x in (codigo, nombre, apellido, carrera, cursos)]
        edad, ciclo = int(edad), int(ciclo)
        if not all([codigo, nombre, apellido, carrera, cursos]) or not 16 <= edad <= 100 or not 1 <= ciclo <= 10:
            raise ValueError('Completa los datos; edad 16-100 y ciclo 1-10.')
        if len(codigo) > 30 or len(nombre) > 80 or len(apellido) > 80 or len(carrera) > 100 or len(cursos) > 500:
            raise ValueError('Los datos son demasiado largos.')
        filas = leer_csv(ESTUDIANTES)
        if any(normalizar(f['codigo']) == normalizar(codigo) for f in filas):
            raise ValueError('El código ya está registrado.')
        cc = normalizar(carrera) == 'ciencias de la computacion'
        filas.append(dict(tipo='CC' if cc else 'REGULAR', codigo=codigo, nombre=nombre, apellido=apellido,
                          edad=edad, ciclo=ciclo, carrera=carrera, cursos=cursos, modalidad_pref=10 if cc else 0))
        guardar_csv(ESTUDIANTES, CAMPOS, filas)


class GestorGrupos:
    def buscar_grupos(self, curso):
        criterio = normalizar(curso)
        return [g for g in leer_csv(GRUPOS) if criterio in normalizar(g['curso'] + ' ' + g['nombre'])]

    def comprobar_codigo(self, codigo):
        codigo = codigo.strip()
        for e in GestorEstudiantes().listar():
            if normalizar(e.codigo) == normalizar(codigo):
                return e.codigo
        raise ValueError('Primero registra un estudiante con ese código.')

    def crear(self, nombre, curso, horario, codigo):
        nombre, curso, horario = nombre.strip(), curso.strip(), horario.strip()
        if not all([nombre, curso, horario]) or any(len(x) > 100 for x in [nombre, curso, horario]):
            raise ValueError('Completa nombre, curso y horario (máximo 100 caracteres).')
        codigo = self.comprobar_codigo(codigo)
        filas = leer_csv(GRUPOS)
        nuevo = str(max([int(g['id']) for g in filas], default=0) + 1)
        filas.append(dict(id=nuevo, nombre=nombre, curso=curso, horario=horario, integrantes=codigo))
        guardar_csv(GRUPOS, CAMPOS_GRUPO, filas)
        return nuevo

    def unir(self, grupo_id, codigo):
        codigo = self.comprobar_codigo(codigo)
        filas = leer_csv(GRUPOS)
        for g in filas:
            if g['id'] == grupo_id:
                miembros = g['integrantes'].split(';') if g['integrantes'] else []
                if codigo in miembros:
                    raise ValueError('El estudiante ya pertenece a este grupo.')
                miembros.append(codigo)
                g['integrantes'] = ';'.join(miembros)
                guardar_csv(GRUPOS, CAMPOS_GRUPO, filas)
                return
        raise ValueError('El grupo no existe.')
