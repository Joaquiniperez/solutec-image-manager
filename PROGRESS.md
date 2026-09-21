# Estado — 2026-09-21

- Rama: codex/stability-audit-20260907. Release v1.1.9: commit 0faa23d.
- Resueltos: persistencia/migración, Sheets, stock, tamaño/configuración,
  búsqueda/galerías, widgets, Drive paginado y scripts/build.
- Verificado: 198 tests; health/smoke/pip check OK. Chrome: copiar URL,
  guardar, sobrescribir y cambiar SKU OK; cero errores de consola.
- Docs corregidos, AGENTS.md creado y auditoría cerrada.
- Build final y ejecutable empaquetado OK: carga local, principal 1000×1000,
  mini 300×300, consola sin errores en la prueba final.
- Instalador: release/SolutecImageManager-Setup-1.1.9.exe.
- Publicada como latest en GitHub: /Joaquiniperez/solutec-image-manager/releases/tag/v1.1.9.
  Repositorio privado; main y tag subidos. Instalador y checksum verificados.
- Fallos del arnés resueltos: venv antiguo incompleto, ruta pytest mal escapada,
  clics sin esperar rerun. Copia nativa oculta reemplazada por iframe soportado.
- Instancias temporales cerradas. No quedan fixes confirmados pendientes.
- Build 1.1.9 desde commit limpio: 198 tests y smoke OK. Versión interna 1.1.9.
- Fuera de este cierre: prueba con credenciales reales.
- Informe completo: docs/AUDIT_2026-09-07.md. No reauditar lo ya verificado.
