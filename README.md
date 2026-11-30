# Easy Cartography

Plugin para **QGIS 4.0 o superior** (Qt6) que crea cartografías completas en unos pocos clics:

1. Pulsa el botón **Easy Cartography** de la barra de herramientas: se abre la interfaz y un prompt te pregunta **qué capas van en el mapa y cuáles en la leyenda**.
2. Elige **estilo, tamaño de hoja, orientación y plantilla**, con el área provisional de la vista actual del mapa. Pulsa **Dibujar área en el mapa** para arrastrar un rectángulo; al soltar vuelves a la interfaz con el área nueva.
3. Revisa la pestaña **Vista real** (por defecto), que renderiza la cartografía con tus capas, o la pestaña **Diseño** (arrastrable).
4. Pulsa **Crear cartografía** y el plugin te pregunta si quieres abrirla en el diseñador. Se genera automáticamente una composición con título, logo, mapa, cuadrícula, mapa de ubicación (con coordenadas), leyenda, escala gráfica, norte y cuadro de información. Queda guardada en el **administrador de composiciones** del proyecto, lista para editar o exportar.

## Características (v0.4.0)

- **Interfaz primero:** el diálogo se abre antes de elegir el área; el área se dibuja desde el propio diálogo.
- **Selección de capas:** prompt con tabla «Mapa / Leyenda» para elegir qué capas se dibujan y cuáles aparecen en la leyenda.
- **Vista real:** pestaña que renderiza la cartografía con tus capas (se actualiza sola; si tarda más de 3 s se desactiva y usas «Actualizar»).
- **Coordenadas en la miniatura** de ubicación.
- **Vista previa interactiva:** arrastra título, leyenda, escala, norte, info, logo, ubicación o el mapa; cambia su tamaño desde las esquinas.
- **Autoajuste:** imanes a márgenes, centro de la hoja y bordes de otros elementos (guías rojas), límites dentro de la hoja y sin solapes entre elementos (el mapa puede quedar debajo). Al crear la composición, la leyenda se ajusta a su contenido (en columnas si no cabe) y leyenda/escala quedan dentro de la hoja.
- **Guardar como plantilla** tus posiciones editadas (horizontal y vertical) para reutilizarlas. Cambiar de plantilla descarta las ediciones.
- **Leyenda inteligente:** por defecto solo capas visibles que tocan el área.
- **Exportación** directa a PDF, PNG o JPG con la resolución elegida.
- **Plantillas y estilos propios en JSON** (ver abajo).
- **Logo** opcional, ubicado según la plantilla.
- **Modo lote:** sigue dibujando áreas con los mismos ajustes; una composición por área (Esc termina).
- **CRS del mapa** a elegir, con atajos para Chile (UTM 18S/19S WGS 84 y SIRGAS 2000, geográficas).
- Tamaños A0–A5, Carta, Oficio, Legal, Tabloide; orientación automática según el área.
- Plantillas incluidas: Clásica, Moderna (mapa a sangre), Minimalista. Estilos: Clásico, Oscuro, Suave, Monocromo.
- Escala ajustada al área (redondeada a una escala estándar) o fija.
- Cuadrícula con intervalos redondos y decimales acordes (metros o grados).
- Recuerda tus últimas opciones.

## Plantillas y estilos propios

El botón *Abrir carpeta de plantillas y estilos propios* del diálogo abre
`<perfil QGIS>/easy_cartography/` con las carpetas `templates/` y `styles/`.
Cada una contiene un `ejemplo.json.example`: cópialo a `algo.json` y edítalo.
Reinicia QGIS (o recarga el plugin) para que aparezca.

- **Plantilla:** posiciones como fracciones de la hoja (0-1) `[x, y, ancho, alto]` para `landscape` y/o `portrait`.
  Obligatorios `map` y `title`; opcionales `legend`, `scalebar`, `north`, `info`, `overview`, `logo`.
  `overlay` lista los elementos que van sobre el mapa con fondo semitransparente.
- **Estilo:** colores `#rrggbb`, `font_family`, `panel_alpha` (0-255) y `title_bg` (o `null` para sin banda).

Los archivos con errores se omiten y el motivo queda en el registro de mensajes de QGIS (pestaña *Easy Cartography*).

## Instalación

Copia o enlaza la carpeta `easy_cartography/` en el directorio de plugins de QGIS:

- Windows: `%APPDATA%\QGIS\QGIS4\profiles\default\python\plugins\`

Reinicia QGIS y actívalo en *Complementos → Administrar e instalar complementos*.
También puedes generar un ZIP con `python scripts/package.py` e instalarlo con *Instalar a partir de ZIP*.

## Estructura

```
easy_cartography/
  plugin.py          flujo principal (botón, herramienta, diálogo, modo lote)
  map_tool.py        selección de área con rectángulo
  dialog.py          interfaz principal con vista real y vista de diseño
  layers_dialog.py   prompt de capas para mapa y leyenda
  preview.py         vista previa interactiva (arrastrar/redimensionar)
  layout_edit.py     imanes, límites y anti-solape (puro Python)
  layout_builder.py  orquesta la creación de la composición
  elements.py        cada elemento (título, mapa, leyenda, escala, norte, logo…)
  exporter.py        exportación a PDF/imagen
  options.py         opciones y presets (puro Python)
  templates.py       posiciones por plantilla (puro Python)
  styles.py          estilos visuales (puro Python)
  user_config.py     plantillas/estilos JSON del usuario (puro Python)
  geometry.py        hojas, escalas, intervalos (puro Python)
  compat.py          resolución tolerante de enumeraciones de la API
tests/               pytest sin QGIS + tests/qgis (integración, requiere Python de QGIS)
```

## Pruebas

```
pip install pytest
pytest tests            # lógica pura
python -m pytest tests/qgis   # integración; con el Python de QGIS 4 (OSGeo4W Shell)
```

## Hoja de ruta

- Traducciones (i18n) con el sistema de QGIS y versión en inglés.
- Atlas a partir de varias áreas en una sola composición.
- Presets de formatos de informe (ordenamiento territorial, ingeniería).
- Separar la lógica de cada elemento en pruebas de integración más finas.

## Licencia

GPL-2.0-or-later (ver `LICENSE`).
