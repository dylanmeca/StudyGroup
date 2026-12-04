const pregunta = document.getElementById('pregunta');
const estado = document.getElementById('estado');
const respuesta = document.getElementById('respuesta');
const tools = document.getElementById('tools');
const resultados = document.getElementById('resultados');
const confirmacion = document.getElementById('confirmacion');
const enviar = document.getElementById('enviar');
const microfono = document.getElementById('microfono');

function hablar(texto) {
    if (!window.speechSynthesis || !texto) return;
    speechSynthesis.cancel();
    const voz = new SpeechSynthesisUtterance(texto);
    voz.lang = 'es-PE';
    speechSynthesis.speak(voz);
}

document.getElementById('leer').onclick = () => hablar(respuesta.textContent);
let porVoz = false;
const Reconocimiento = window.SpeechRecognition || window.webkitSpeechRecognition;
if (Reconocimiento) {
    const reconocimiento = new Reconocimiento();
    reconocimiento.lang = 'es-PE';
    reconocimiento.onresult = evento => {
        pregunta.value = evento.results[0][0].transcript.slice(0, 500);
        porVoz = true;
        document.getElementById('form-ia').requestSubmit();
    };
    reconocimiento.onstart = () => { estado.textContent = 'Escuchando...'; microfono.disabled = true; };
    reconocimiento.onend = () => { microfono.disabled = enviar.disabled; if (estado.textContent === 'Escuchando...') estado.textContent = ''; };
    reconocimiento.onerror = () => { estado.textContent = 'No se pudo reconocer la voz. Escribe tu consulta.'; };
    microfono.onclick = () => { try { reconocimiento.start(); } catch (e) { estado.textContent = 'Micrófono ocupado.'; } };
} else {
    microfono.disabled = true;
    estado.textContent = 'Tu navegador no admite reconocimiento de voz. Prueba Chrome o Edge.';
}

document.getElementById('form-ia').onsubmit = async evento => {
    evento.preventDefault();
    if (enviar.disabled) return;
    const leer = porVoz;
    porVoz = false;
    enviar.disabled = true;
    microfono.disabled = true;
    estado.textContent = 'Consultando Gemini...';
    respuesta.textContent = '';
    tools.textContent = '';
    resultados.replaceChildren();
    confirmacion.replaceChildren();
    try {
        const peticion = await fetch('/asistente', {
            method: 'POST', headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({pregunta: pregunta.value})
        });
        const datos = await peticion.json();
        respuesta.textContent = datos.respuesta;
        tools.textContent = 'Tool Calling: ' + (datos.herramientas?.join(' | ') || 'Sin llamada') + (datos.modelo ? ' | Modelo: ' + datos.modelo : '');
        for (const resultado of datos.resultados || []) {
            if (resultado.accion) { prepararFormulario(resultado); continue; }
            if (resultado.error || resultado.total === undefined) continue;
            const p = document.createElement('p');
            p.textContent = 'Total encontrado: ' + resultado.total + ' (hasta 10 resultados visibles)';
            resultados.appendChild(p);
            const lista = document.createElement('ul');
            for (const item of resultado.grupos || resultado.perfiles || []) {
                const li = document.createElement('li');
                li.textContent = item.nombre ? `${item.nombre} (ID ${item.id}) - ${item.curso} - ${item.horario}` : `${item.carrera} - ciclo ${item.ciclo} - ${item.cursos.join(', ')}`;
                lista.appendChild(li);
            }
            resultados.appendChild(lista);
        }
        if (leer) hablar(datos.respuesta);
        estado.textContent = peticion.ok ? 'Consulta finalizada.' : 'No se completó la consulta.';
    } catch (error) {
        estado.textContent = 'No se pudo conectar con FastAPI.';
    } finally { enviar.disabled = false; microfono.disabled = !Reconocimiento; }
};

function prepararFormulario(datos) {
    const form = document.createElement('form');
    form.method = 'post';
    form.action = '/';
    const campos = datos.accion === 'crear' ? ['accion', 'nombre', 'curso', 'horario'] : ['accion', 'grupo_id'];
    const titulo = document.createElement('h3');
    titulo.textContent = datos.accion === 'crear' ? 'Confirmar creación de grupo' : 'Confirmar unión a ' + datos.nombre;
    form.appendChild(titulo);
    for (const campo of campos) {
        const input = document.createElement('input');
        input.name = campo;
        input.value = datos[campo];
        input.required = true;
        if (campo === 'accion') input.type = 'hidden';
        else {
            const label = document.createElement('label');
            label.textContent = campo + ': ';
            label.appendChild(input);
            form.appendChild(label);
            continue;
        }
        form.appendChild(input);
    }
    const codigo = document.createElement('input');
    codigo.name = 'codigo'; codigo.placeholder = 'Código de estudiante'; codigo.required = true;
    codigo.setAttribute('aria-label', 'Código de estudiante');
    form.appendChild(codigo);
    const boton = document.createElement('button');
    boton.textContent = 'Confirmar y guardar';
    form.appendChild(boton);
    confirmacion.replaceChildren(form);
}
