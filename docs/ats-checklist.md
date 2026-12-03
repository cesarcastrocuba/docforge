# Verificar la lectura ATS antes de postular

Ejecute `uv run docforge ats-check <directorio>` sobre un borrador compilado
(`draft.md`, `draft.pdf`, `draft.docx`). También acepta la ruta a `draft.md`.
Un error devuelve código 1 y bloquea `validate` y, por esa vía, `publish`.
Los avisos permiten continuar, pero requieren revisión humana. `ats-check` no
compila ni genera vistas previas. Todo el análisis de DocForge es local: no usa
parsers comerciales ni transmite documentos.

## Comprobaciones locales

| Control | Criterio |
|---|---|
| Lectura | `pdftotext` (Poppler, obligatorio) y `python-docx` deben recuperar al menos el 98 % de las palabras visibles del borrador en orden. Incluye nombre, subtítulo y contacto; excluye claves YAML, notas de versión y destinos de enlaces que no son texto visible. Se normalizan mayúsculas, ligaduras, puntuación y cortes de palabra por salto de línea. |
| PDF | Texto extraíble en cada página, fuentes incrustadas con mapa Unicode, árbol de estructura marcado, sin cifrado ni JavaScript. |
| DOCX | Sin contenido en tablas, cuadros de texto, cabeceras o pies; encabezados con estilos Word y listas con definiciones reales de numeración. |
| Contacto | Email, teléfono de 7–15 dígitos y LinkedIn detectables en las primeras 120 palabras de cada formato. Los valores declarados deben coincidir. URL con caracteres no ASCII: aviso. |
| Secciones | Diccionario explícito es/en; encabezados desconocidos o ausencia de una sección estándar de experiencia: aviso. |
| Puestos | Empresa, cargo y fecha por puesto. Use `### Company | Job Title` seguido de las fechas. También se admiten separadores ` – `, ` at ` y ` en `; para experiencia resumida, una viñeta `Company | Job Title | Location | 2010–2015`. |
| Fechas | Mes escrito y año, `YYYY-MM`, `YYYY/MM`, `MM/YYYY`, o año solo; `Present`/`Actualidad` como final abierto. Mezclar formatos de mes/año es error; mezclar precisión anual con mensual es aviso, útil para experiencia antigua resumida. |
| Archivo | Cada PDF y DOCX debe tener nombre ASCII sin espacios y pesar como máximo 2 000 000 bytes. |
| Texto prohibido | Error ante caracteres invisibles de formato/ancho cero, palabras con mezcla de letras latinas y griegas/cirílicas, letras matemáticas/de ancho completo usadas como homoglifos, o repetición excesiva. Se consideran sospechosas siete repeticiones consecutivas de una frase de hasta seis palabras, o una palabra de cuatro letras o más repetida al menos quince veces y con más del 12 % de los tokens. |
| Texto oculto | Error ante HTML oculto explícito, propiedades de ocultación DOCX, texto blanco o de tamaño ≤1 pt, o texto PDF con renderizado invisible, transparencia casi nula o tamaño ≤1 pt. |

Los controles se aplican al CV (`curriculum`). Las cartas (`cover_letter`)
reciben los mismos controles de lectura, contacto, estructura y archivo, sin
secciones ni puestos. Los documentos `generic` no reciben controles ATS.

El renderizador usa `HTML.write_pdf(..., pdf_tags=True)` para CV y cartas;
la opción está confirmada en el código instalado de WeasyPrint 70.0 y en su
[documentación oficial](https://doc.courtbouillon.org/weasyprint/v70.0/api_reference.html).
Etiquetar no equivale a certificar PDF/UA ni garantiza que un ATS interprete
correctamente el contenido.

Estas reglas son conservadoras: texto blanco sobre un fondo oscuro también
requiere revisión del diseño. Los detectores de ocultación, homoglifos y relleno
son heurísticos; no constituyen una auditoría contra toda posible ofuscación.
La correspondencia del 98 % admite pequeñas diferencias de extracción, pero no
certifica cada campo. Un documento con dos columnas puede conservar palabras y
perder asociaciones: la prueba de autorrelleno sigue siendo necesaria.

## Prueba manual por plataforma, sin enviar candidatura

Esta sección es un procedimiento para el titular de los datos, **no una tarea
que DocForge ejecute**. Subir un archivo ya transmite datos a la plataforma,
aunque no se pulse enviar. No realice esa prueba con datos personales sin
autorización; puede usar una copia con datos ficticios. No se ha efectuado ninguna
subida real como parte de esta fase.

1. Seleccione un portal del empleador que use la plataforma y un archivo concreto
   (nombre, versión y SHA-256). Pruebe PDF y DOCX por separado si el portal acepta
   ambos; evite mezclar resultados con un perfil o candidatura anterior.
2. Abra el formulario y llegue únicamente a la carga y al autorrelleno. Los pasos
   y campos dependen de la configuración del empleador. Si no ofrece parsing o
   requiere enviar para verlo, anote **no verificable** y deténgase.
3. Antes de corregir nada, compare los campos visibles con el documento: nombre,
   email, prefijo y número de teléfono, LinkedIn, ubicación, empresa/cargo/fechas
   de **cada** puesto, estudios e idiomas. Campo que no se muestra: **no expuesto**,
   no «correcto».
4. Anote omisiones, divisiones, fusiones y fechas mal interpretadas en el registro
   inferior. No pulse `Submit`, `Submit Application`, `Enviar candidatura` ni un
   botón equivalente. Cierre o descarte el borrador si el portal lo permite.

| Plataforma | Hasta dónde avanzar y qué observar |
|---|---|
| Workday | En el portal del empleador, abra `Apply` y elija `Autofill with Resume` si aparece. Suba el archivo nuevo y llegue a los campos de información/experiencia. Compruebe especialmente que no reutiliza la última candidatura o un perfil guardado. Deténgase antes de enviar. [Configuración oficial de solicitudes](https://doc.workday.com/admin-guide/en-us/human-capital-management/recruiting/job-applications/ijz1499291475964.html). |
| Greenhouse | Abra el formulario de la oferta. Si ofrece `Autofill my application`, cargue el CV y examine los valores propuestos; puede requerir MyGreenhouse. No use información de un CV guardado para validar otro archivo. Si el formulario solo adjunta el documento, registre parsing no verificable. Deténgase antes de enviar. [FAQ oficial para candidatos](https://support.greenhouse.io/hc/en-us/articles/43418495049499-MyGreenhouse-FAQ-for-Candidates). |
| Lever | En el formulario, use `Attach Resume/CV` o el control de carga equivalente. Revise los campos que se completen, en particular nombre, email y enlaces. La experiencia puede no exponerse en el formulario; no infiera su resultado. Deténgase antes de `Submit application`. [Lectura de CV en Lever](https://help.lever.co/s/article/Understanding-Resume-Parsing), [documentación de carga](https://hire.lever.co/developer/documentation). |
| Taleo | Acceda al Career Section del empleador. Busque el paso `Resume Upload`/carga de CV, si tiene Resume Parsing habilitado. Cargue el archivo y revise información personal, educación y experiencia cuando estén disponibles. No seleccione envío final. Si solo existe adjunto sin importación, registre no verificable. [Configuración oficial del flujo](https://docs.oracle.com/en/cloud/saas/taleo-enterprise/24d/otcug/implementing-career-section.pdf). |
| iCIMS | Entre al portal del empleador y al paso de perfil; cargue el CV antes de escribir los demás campos para poder observar el parsing. Revise el perfil propuesto y deténgase antes de enviar la solicitud. Un perfil puede quedar guardado aun sin candidatura. [Guía oficial del candidato](https://community.icims.com/s/article/Candidate-Guide-to-the-iCIMS-Talent-Platform). |

## Registro de resultados

Mantenga el registro con datos reales fuera del repositorio público. No copie
valores personales a incidencias: describa el tipo de error o use ejemplos ficticios.
No marque una plataforma como probada sin haber observado su autorrelleno.

```text
Fecha y persona que revisa:
Plataforma / empleador / URL de la oferta:
Archivo / versión / SHA-256 / formato:
Perfil previo usado: sí/no (si sí, explicar posible contaminación)
Resultado: correcto / errores / no verificable
Campo: nombre / email / teléfono / LinkedIn / puesto N / estudios / otro
Esperado (anonimizado):
Detectado (anonimizado):
Error: omitido / dividido / fusionado / fecha incorrecta / otro
Campos no expuestos:
Acción propuesta:
Candidatura enviada: NO
Borrador descartado: sí/no/no disponible
```

Ante una diferencia, distinga un problema del documento de una limitación del
portal. Repita solo con el archivo corregido y conserve su identificación para
comparar resultados.
