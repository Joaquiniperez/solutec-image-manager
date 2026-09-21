# Solutec Image Manager: instrucciones de trabajo

## Alcance y verificación

- Al retomar, leer primero PROGRESS.md y continuar desde su estado; mantenerlo
  breve y actualizado, sin repetir verificaciones ya aprobadas.

- Proyecto Python/Streamlit local; no modificar otros repositorios.
- Leer docs/AUDIT_2026-09-07.md para evidencia y resolución de la auditoría.
- Mantener cambios pequeños, reproducir bugs antes del fix y ejecutar las
  pruebas afectadas. No declarar una versión lista por inspección de código.
- No usar datos, credenciales ni hojas reales en tests. Usar tmp_path,
  catálogos sintéticos, AppTest y gateways simulados.
- Preservar cambios ajenos, datos legacy y respaldos. No borrar cachés o bases
  operativas como método de reparación.

## Comandos (desde la raíz, Python 3.11+)

- Runtime: python -m pip install -r requirements-lock.txt
- Desarrollo: python -m pip install -r requirements-dev.txt
- Build: python -m pip install -r requirements-build.txt
- Tests: python -B -m pytest -q -p no:cacheprovider --basetemp <TEMP_UNICO>
- Salud: python -B test_app.py
- Recorrido offline: python -B scripts/smoke_pipeline.py
- Dependencias: python -m pip check
- Diff: git diff --check
- Ejecutar: python -m streamlit run app.py (o run.bat / bash run.sh).
- Instalador Windows: powershell -ExecutionPolicy Bypass -File
  build_installer.ps1 -Python <PYTHON_DEL_VENV>. Requiere Inno Setup 6.
- No hay un linter configurado; no afirmar una pasada de lint inexistente.
- En PYTEST_ADDOPTS usar rutas con / y comillas si contienen espacios:
  pytest interpreta backslashes como escapes. Preferir un TEMP corto en
  Windows para las pruebas de ejecutables .NET.

## Arquitectura confirmada

- SQLite data/solutec.db es la única autoridad del workflow, búsqueda guardada
  y auditoría. session_state solo mantiene interacción y datos transitorios.
- El CSV configurado es el catálogo operativo/snapshot de Sheets; SQLite
  conserva una copia parcial del catálogo, no reemplaza su lectura.
- Los JPEG de output/imagenes_aprobadas son el inventario físico.
- estado_imagenes.json es entrada legacy: migrar solo SKUs ausentes en una
  transacción, conservar SQLite existente y el archivo original. Un fallo
  no puede marcar la migración como completada.
- Cachés y candidatos JSON son auxiliares distintos. No migrarlos ni borrarlos
  confundiendo su función con la autoridad del workflow.
- Si aparecen datos legacy divergentes, pedir una decisión antes de elegir
  qué fuente gana fuera de la regla de migración ya confirmada.
- Guardar una imagen requiere aprobación manual. Variantes 1–4; miniatura
  derivada de la composición principal, sin aplicar márgenes por segunda vez.
- Respetar CANVAS_SIZE, MINI_SIZE y JPEG_QUALITY. CONFIG_ERRORS debe detener
  la app antes de inicializar persistencia o clientes.
- Cola de trabajo: stock positivo o disponibilidad explícita y foto principal
  ausente en catálogo. Stock vacío/desconocido no demuestra disponibilidad.
- Keys de widgets repetibles: contexto + SKU + variante/ID. Candidatos online
  deben incluir identidad de URL, no solo índice.
- Resultados y previews están ligados al SKU. Cambiar producto descarta
  previsualizaciones/confirmaciones transitorias.
- Todas las previews remotas se descargan server-side; no hotlink directo.
- Drive readonly: paginación, límites, reintentos acotados. La UI consulta
  explícitamente y carga hasta cuatro previews por página.
- Sheets solo escribe cambios previsualizados: revalidar destino, estado local,
  SKU, encabezados y valores antes de aplicar. Marcar únicamente SKUs escritos.
- Relevancia: rechazar contradicciones explícitas; host oficial por hostname.
  Galerías deben excluir recomendaciones. La moderación por metadata/SafeSearch
  no reemplaza la revisión humana de imágenes.

## Convenciones

- Python UTF-8, cuatro espacios, pathlib, helpers con responsabilidades pequeñas.
- Mensajes de operador en español; errores recuperables visibles, detalles en logs.
- Usar APIs Streamlit soportadas (width en lugar de use_container_width).
- Mantener lock de runtime separado de herramientas de desarrollo/build.
- Builds deben abortar ante errores y validar artefactos nuevos. Verificar en
  una copia temporal sin .env, datos, output ni credenciales de producción.
- No publicar, cambiar visibilidad del repositorio ni reemplazar instalaciones
  operativas como parte implícita de una auditoría.
