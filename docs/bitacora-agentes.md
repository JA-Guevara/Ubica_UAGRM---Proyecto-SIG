# Bitácora de agentes

Cada agente agrega su cierre al final, con el formato que indica su tarea. No se borran entradas.

<!-- Cierres de la etapa 1 (docs/etapa-1-portal) -->

### W0.1 · 2026-12-04 · A2
- Archivos: apps/portal/urls.py, apps/portal/views.py eliminado, apps/portal/views/__init__.py, apps/portal/views/publico.py, apps/portal/views/ficha.py, apps/portal/views/api.py, apps/portal/views/acceso.py, apps/portal/views/panel.py, apps/portal/templates/portal/base.html, apps/portal/static/portal/css/tokens.css, apps/portal/static/portal/css/base.css, apps/portal/static/portal/js/theme.js
- Verificación: python UbicaUAGRM/docs/etapa-1-portal/verificar.py W0.1 → FALLA por GDAL/GEOS ausentes y por la ausencia de repositorio Git
- Desviaciones del plan: no se pudo ejecutar manage.py check ni resolve las rutas por el fallo de carga de GDAL; no se afirmó que Django pasara
- Mejoras propuestas: ninguna

### W0.3 · 2026-12-04 · A2
- Archivos: apps/portal/tests.py eliminado, apps/portal/tests/__init__.py, apps/portal/tests/test_api.py, apps/portal/tests/test_contrato.py, apps/portal/tests/test_publico.py, apps/portal/tests/test_ficha.py
- Verificación: python UbicaUAGRM/docs/etapa-1-portal/verificar.py W0.3 → FALLA solo por la ausencia de repositorio Git; py_compile de los 4 archivos pasó
- Desviaciones del plan: apps/geodatos/tests/datos.py no existe actualmente, aunque los archivos de prueba usan la interfaz requerida crear_datos_prueba(); no se ejecutaron Django tests por GDAL/GEOS ausentes
- Mejoras propuestas: ninguna
