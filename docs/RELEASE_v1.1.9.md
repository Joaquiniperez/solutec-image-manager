# Solutec Image Manager v1.1.9

Correcciones de estabilidad para el flujo de búsqueda, aprobación y carga de imágenes.

- Guardado y sobrescritura consistentes entre interacciones; búsqueda editada
  persistida y restaurada.
- SQLite preservado durante la migración del estado antiguo; sin escrituras
  redundantes cuando el estado no cambia.
- Validación de SKU duplicado, stock disponible y configuración de tamaños/calidad.
  El editor respeta el tamaño configurado y genera la miniatura desde la principal.
- Sheets revalida fila, SKU, encabezados, datos locales y destino. Solo marca
  como actualizados los productos incluidos en los cambios aplicados.
- Búsqueda con controles de marca/modelo/capacidad, dominios oficiales por host
  y extracción de imágenes originales de galerías compatibles.
- Drive de solo lectura con reintentos acotados y carga explícita de hasta
  cuatro previsualizaciones por página.
- Copia de URL corregida; APIs de Streamlit actualizadas; instalación y
  arranque independientes del directorio desde donde se ejecuten.

## Instalación

Descargar y ejecutar **SolutecImageManager-Setup-1.1.9.exe**.
Incluye Python y dependencias; no usar los ZIP de código fuente como instalador.
Cerrar la aplicación antes de actualizar. Los archivos de trabajo se conservan
en %LOCALAPPDATA%/SolutecImageManager.

## Verificación

198 pruebas automatizadas, smoke del pipeline y dependencias sin conflictos.
Pruebas en Chrome de copiar URL, guardar, sobrescribir y cambiar producto.
Ejecutable empaquetado validado con carga local y generación de principal/mini.
Integraciones de Google verificadas con servicios simulados; no se hicieron
escrituras de prueba en la planilla operativa.

Las fuentes oficiales dependen de cada sitio y la aprobación visual sigue
siendo manual. Detalles en docs/AUDIT_2026-09-07.md.
