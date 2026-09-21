# Estado — 2026-09-21

- Rama: codex/stability-audit-20260907. Código corregido hasta d3c7dc6.
- Resueltos: persistencia/migración, Sheets, stock, tamaño/configuración,
  búsqueda/galerías, widgets, Drive paginado y scripts/build.
- Verificado: 198 tests; health/smoke/pip check OK. Chrome: copiar URL,
  guardar, sobrescribir y cambiar SKU OK; cero errores de consola.
- Docs corregidos, AGENTS.md creado y auditoría cerrada.
- Build final y ejecutable empaquetado OK: carga local, principal 1000×1000,
  mini 300×300, consola sin errores en la prueba final.
- Instalador: release/audit-20260921/SolutecImageManager-Setup-1.1.8-audit.exe.
  Conserva versión interna 1.1.8; no publicado ni instalado.
- Fallos del arnés resueltos: venv antiguo incompleto, ruta pytest mal escapada,
  clics sin esperar rerun. Copia nativa oculta reemplazada por iframe soportado.
- Instancias temporales cerradas. No quedan fixes confirmados pendientes.
- Publicación autorizada: preparando v1.1.9 con versión interna e instalador
  propios. Sigue: build aislado, subida de código/tag y release privada.
- Fuera de este cierre: prueba con credenciales reales.
- Informe completo: docs/AUDIT_2026-09-07.md. No reauditar lo ya verificado.
