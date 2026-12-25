# Especificación reproducible: Calibre Multiusuario + Kobo (KEPUB 1:1) + Backup Google Drive

Este documento describe la arquitectura exacta, la configuración de Calibre, los plugins, los flujos operativos y los procedimientos de recuperación para reproducir este entorno desde cero en Windows (manualmente o mediante un agente de IA).

---

## 1. Objetivo y reglas de oro

1. **Separación multiusuario estricta:** Cada persona tiene su propia biblioteca local de Calibre (con su propia base de datos `metadata.db` y columnas personalizadas):
   - `C:\Calibre\Manu` — Biblioteca principal (trazabilidad completa, progreso de lectura y backup en Google Drive).
   - `C:\Calibre\Mama` — Biblioteca independiente (no contamina `Manu`, no entra en el backup de `Manu`).
   - `C:\Calibre\Mar` — Biblioteca independiente (vacía inicialmente).
2. **Bibliotecas activas estrictamente locales:** Nunca abrir una biblioteca de Calibre directamente desde una carpeta sincronizada en tiempo real por Google Drive. El respaldo se ejecuta solo cuando todos los procesos de Calibre están cerrados.
3. **Formato maestro único en `Manu`:** Almacenar únicamente archivos `.epub` limpios en el PC (sin duplicar `.kepub` ni `.mobi`). La conversión `.epub` → `.kepub.epub` se realiza **al vuelo** al enviar al Kobo.
4. **Mapeo 1:1 `#origen` → Colecciones Kobo:** Solo la columna personalizada `#origen` genera colecciones en el Kobo (sin mezclar `tags`).
5. **Control total sobre libros comprados en Rakuten Kobo (`update_purchased_kepubs = false`):** Permite reemplazar los descargados de la tienda por la versión `.kepub.epub` sin DRM enviada desde Calibre para leer con **Kobalt** y mantener la colección `Rakuten` 1:1 sin duplicados.
6. **Progreso de lectura portable entre Kobos:** Una única columna `#porcentaje` (`0`–`100`) vinculada a **Kobo Utilities** permite guardar y restaurar libros leídos/empezados si se cambia de lector.

---

## 2. Entorno y componentes

| Componente | Detalle |
|---|---|
| **SO** | Windows 11 Home (PowerShell 5.1) |
| **Calibre** | 9.13+ (`C:\Program Files\Calibre2\`). **KEPUB nativo integrado en `KOBOTOUCH`** (Calibre 8+): **NO instalar `KoboTouchExtended`** (obsoleto). |
| **Lector** | Kobo Clara Colour (montado en `D:\` al conectar por USB) |
| **Software en el Kobo** | **NickelMenu** (solo `rotacion` en `D:\.adds\nm\rotacion`) y **Kobalt** (`D:\.adds\kobalt`). Plugin **eBiblio eliminado** (`D:\.adds\ebiblio\` y `D:\.adds\nm\ebiblio`). |
| **Google Drive** | **Google Drive para escritorio** (`winget install --id Google.GoogleDrive --exact`), montado como unidad virtual (p. ej. `G:\Mi unidad`). **No** activar copia de seguridad automática de carpetas del PC ni añadir `KOBOeReader` en Drive. |

> **¿Por qué Google Drive para escritorio + `robocopy /MIR` en vez de `rclone`?**
> El OAuth Client ID público compartido de `rclone` suele bloquear nuevas autorizaciones con `Error 403: rate_limit_exceeded`. Google Drive para escritorio evita tener que crear un proyecto/credenciales en Google Cloud y permite copias incrementales rápidas y seguras con `robocopy /MIR`.

---

## 3. Columnas personalizadas de `C:\Calibre\Manu`

| Lookup name | Nombre visible | Tipo | Configuración `display` | Uso |
|---|---|---|---|---|
| `#origen` | `Origen` | `enumeration` (`is_multiple=False`) | `{"enum_values": ["Físico", "Rakuten", "Biblioteca", "Dominio público"], "enum_colors": [], "use_decorations": 0}` | Fuente única 1:1 para colecciones en el Kobo. |
| `#porcentaje` | `Leído (%)` | `int` (`is_multiple=False`) | `{"number_format": "{0}%"}` | Progreso de lectura (`0`–`100`). **No** se crean columnas de ubicación ni última lectura para mantener el esquema limpio. |

### Estado inicial de referencia de `C:\Calibre\Manu` (19 libros, todos `.epub`)
- **`Físico` (10):** *1984*, *Rebelión en la granja*, *Al sur de la frontera, al oeste del Sol*, *Tokio blues*, *La perla (ed. Edhasa)*, *Muerte en las nubes*, *La señora March*, *Fuego en la garganta*, *El portal de los dioses ferales (Carl el Mazmorrero 4)*, *Los años de peregrinación del chico sin color*.
- **`Biblioteca` (3):** *La metamorfosis*, *Crónica de una muerte anunciada*, *Las uvas de la ira*.
- **`Dominio público` (1):** *De la Brevedad de la Vida*.
- **`Rakuten` (3):** *La muerte de Ivan Illich*, *El ojo de la novia frenopática*, *El conde de Montecristo*.
- **Sin `#origen` asignado aún (2):** *Crimen y castigo* (`5%`), *Actos humanos* (`100%`).
- **Progreso `#porcentaje`:** 14 al `100%`, 1 al `5%` (*Crimen y castigo*), 4 al `0%` (*Fuego en la garganta*, *La señora March*, *Muerte en las nubes*, *Las uvas de la ira*).

---

## 4. Plugins de Calibre

| Plugin | Versión | Estado / Uso |
|---|---|---|
| `DeDRM` | `10.0.9` | Activo (eliminación de DRM en importación desde PC). |
| `Obok DeDRM` | `10.0.9` | Activo (importación Kobo → Calibre de libros comprados descargados en el Kobo). |
| `Kobo Utilities` | `2.29.0` | Activo ([janlarres/kobo-utilities](https://github.com/janlarres/kobo-utilities/releases/latest)). Vinculado a `#porcentaje` para guardar/restaurar progreso y respaldar `KoboReader.sqlite`. |
| `DeACSM` | — | **Eliminado** (restos inactivos de eBiblio/ACSM borrados de `%APPDATA%\calibre\plugins\`). |
| `KoboTouchExtended` | — | **NO instalar** (obsoleto en Calibre 8/9+). |

### Instalación de `Kobo Utilities` por CLI
```powershell
$zip = "$env:TEMP\KoboUtilities-v2.29.0.zip"
Invoke-WebRequest -Uri "https://github.com/janlarres/kobo-utilities/releases/download/v2.29.0/KoboUtilities-v2.29.0.zip" -OutFile $zip -Headers @{"User-Agent"="setup"}
& "C:\Program Files\Calibre2\calibre-customize.exe" -a $zip
Remove-Item $zip -Force
```

### Configuración manual única dentro de Calibre (`Kobo Utilities`)
1. Abrir Calibre en `C:\Calibre\Manu`.
2. **Kobo Utilities → Personalizar complemento**.
3. En **Percent read column**, seleccionar `#porcentaje` (`Leído (%)`).
4. *(Opcional)* Activar copia de seguridad automática de `KoboReader.sqlite` al conectar el dispositivo.

---

## 5. Configuración exacta de Calibre (`%APPDATA%\calibre\`)

### Parámetros clave
- **`global.py.json`:**
  - `library_path`: `"C:\\Calibre\\Manu"`
  - `manage_device_metadata`: `"on_connect"` (*Gestión automática*)
- **`device_drivers_KOBOTOUCH.py.json`:**
  - `kepubify`: `true`
  - `manage_collections`: `true`
  - `use_collections_columns`: `true`
  - `collections_columns`: `"#origen"`
  - `create_collections`: `true`
  - `delete_empty_collections`: `true`
  - `update_device_metadata`: `true`
  - `update_purchased_kepubs`: `false`
- **`gui.json`:**
  - `library_usage_stats`: `{"C:/Calibre/Manu": 10, "C:/Calibre/Mama": 2, "C:/Calibre/Mar": 1}`

### Script Python reproducible (ejecutar con Calibre CERRADO)
Guardar como UTF-8 y ejecutar con `"C:\Program Files\Calibre2\calibre-debug.exe" configurar_calibre.py`:

```python
# -*- coding: utf-8 -*-
import os, json
from calibre.utils.config import prefs
from calibre.devices.kobo.driver import KOBOTOUCH

# 1. Preferencias globales
prefs['library_path'] = r'C:\Calibre\Manu'
prefs['manage_device_metadata'] = 'on_connect'

# 2. Controlador nativo KOBOTOUCH (KEPUB al vuelo + colecciones 1:1)
c = KOBOTOUCH._config()
c.set('kepubify', True)
c.set('manage_collections', True)
c.set('use_collections_columns', True)
c.set('collections_columns', '#origen')
c.set('create_collections', True)
c.set('delete_empty_collections', True)
c.set('update_device_metadata', True)
c.set('update_purchased_kepubs', False)

# 3. Registrar las 3 bibliotecas en gui.json
gui_path = os.path.join(os.environ['APPDATA'], 'calibre', 'gui.json')
with open(gui_path, 'r', encoding='utf-8') as f:
    gui = json.load(f)

stats = gui.get('library_usage_stats', {})
stats = {k: v for k, v in stats.items() if k.replace('\\', '/').lower() != 'c:/libros'}
stats['C:/Calibre/Manu'] = 10
stats['C:/Calibre/Mama'] = 2
stats['C:/Calibre/Mar'] = 1
gui['library_usage_stats'] = stats

with open(gui_path, 'w', encoding='utf-8') as f:
    json.dump(gui, f, indent=2, ensure_ascii=False)
```

### Creación de columnas personalizadas por CLI (`calibre-debug.exe`, UTF-8)
```python
# -*- coding: utf-8 -*-
from calibre.db.legacy import LibraryDatabase

db = LibraryDatabase(r'C:\Calibre\Manu')
api = db.new_api
existing = api.field_metadata.custom_field_metadata()

if '#origen' not in existing:
    api.create_custom_column(
        label='origen',
        name='Origen',
        datatype='enumeration',
        is_multiple=False,
        display={
            'enum_values': ['Físico', 'Rakuten', 'Biblioteca', 'Dominio público'],
            'enum_colors': [],
            'use_decorations': 0,
        },
    )

if '#porcentaje' not in existing:
    api.create_custom_column(
        label='porcentaje',
        name='Leído (%)',
        datatype='int',
        is_multiple=False,
        display={'number_format': '{0}%'},
    )

db.close()
```

---

## 6. Workflows operativos

### A. Libros externos (Físico / Biblioteca / Dominio público): Calibre → Kobo
1. Seleccionar la biblioteca correcta (`Manu` para Manu; `Mama` o `Mar` para ellas).
2. Importar el `.epub` limpio en Calibre.
3. En `Manu`, asignar `#origen` (obligatorio) y, si aplica, `#porcentaje` (p. ej. `100` si ya fue leído en papel).
4. Conectar el Kobo y pulsar **Enviar al dispositivo**. Calibre convierte al vuelo a `.kepub.epub` y asigna la colección 1:1.

### B. Libros comprados en Rakuten Kobo (sin duplicados y compatibles con Kobalt): Kobo → Calibre → Kobo
1. Comprar y descargar el libro en el Kobo por Wi-Fi (o en Kobo Desktop).
2. Conectar el Kobo al PC y abrir Calibre en `C:\Calibre\Manu`.
3. Pulsar **`Obok DeDRM`** en la barra de herramientas, seleccionar el libro y aceptar: se importa como `.epub` limpio sin DRM.
4. Asignar **`#origen = Rakuten`** (y `#porcentaje` si procede).
5. En el Kobo, hacer **Quitar descarga** en el libro oficial de la tienda *(evita duplicados)*.
6. En Calibre, pulsar **Enviar al dispositivo**: llega como `.kepub.epub` sin DRM, listo para **Kobalt** y dentro de la colección `Rakuten`.

### C. Respaldo espejo a Google Drive (manual, tras cerrar Calibre)
Archivos desplegados en `C:\Calibre\` (copiados en esta carpeta `backups/` del repositorio):
- `backups/backup_manu.ps1` → `C:\Calibre\backup_manu.ps1`
- `backups/Respaldar_Manu.bat` → `C:\Calibre\Respaldar_Manu.bat`
- Acceso directo en el Escritorio: `Respaldar Calibre (Manu).lnk` (apunta a `C:\Calibre\Respaldar_Manu.bat`).

**¿Qué hace `backup_manu.ps1`?**
1. Verifica que ningún proceso de Calibre (`calibre`, `calibre-parallel`, `calibre-server`, `ebook-viewer`, `ebook-edit`) está en ejecución. Si alguno está abierto, aborta con código `1`.
2. Regenera `C:\Calibre\catalogo_libros_manu.csv`:
   ```powershell
   calibredb catalog "C:\Calibre\catalogo_libros_manu.csv" `
     --with-library "C:\Calibre\Manu" `
     --fields "title,authors,#origen,#porcentaje,series" `
     --sort-by title
   ```
   *(En PowerShell 5.1 las comillas en `--fields "..."` son obligatorias para que `,` no se interprete como array ni `#` como comentario).*
3. Autodetecta la unidad montada de Google Drive para escritorio buscando `Mi unidad` o `My Drive` en todas las letras de unidad.
4. Ejecuta espejo unidireccional exclusivo de `C:\Calibre\Manu`:
   ```powershell
   robocopy "C:\Calibre\Manu" "<DriveRoot>\Backups\Calibre_Manu" /MIR /R:2 /W:2 /NP
   ```
   *(Códigos `0`–`7` = éxito; solo `>= 8` es error).*
5. Copia `C:\Calibre\catalogo_libros_manu.csv` → `<DriveRoot>\Backups\catalogo_libros_manu.csv`.

**Nota de codificación:** `backup_manu.ps1` debe guardarse siempre en **UTF-8 con BOM** para que Windows PowerShell 5.1 muestre correctamente las tildes.

---

## 7. Recuperación y mantenimiento

### A. Estrenar un Kobo nuevo (sin perder libros leídos)
1. Conectar el Kobo nuevo a Calibre (`C:\Calibre\Manu`) y enviar los libros (se crean `.kepub.epub` y colecciones `#origen` 1:1).
2. Expulsar el Kobo para que importe los libros nuevos.
3. Volver a conectar el Kobo a Calibre.
4. Ejecutar **Kobo Utilities → Store/Restore current bookmark → Restore** (con *Percent read* marcado) para aplicar todos los valores de `#porcentaje`.

### B. Restaurar `C:\Calibre\Manu` desde Google Drive
1. Asegurarse de que Calibre está cerrado.
2. Copiar `G:\Mi unidad\Backups\Calibre_Manu` → `C:\Calibre\Manu`.
3. Abrir Calibre y verificar integridad de la biblioteca (*Biblioteca → Mantenimiento de la biblioteca → Comprobar biblioteca*).

### C. Reparar `D:\.kobo\KoboReader.sqlite` corrupto sin cerrar sesión
Si Calibre muestra `apsw.CorruptError: database disk image is malformed`:
1. **Siempre** hacer copia de seguridad previa de `D:\.kobo\KoboReader.sqlite` (p. ej. `C:\Calibre\KoboReader_corrupt_backup_YYYYMMDD.sqlite`).
2. Ejecutar `sqlite3 <backup> .dump > dump.sql`.
3. Parchear duplicados en `Event` (`INSERT INTO Event VALUES(` → `INSERT OR IGNORE INTO Event VALUES(`).
4. Reconstruir una BD nueva: `sqlite3 rebuilt.sqlite < dump.sql`.
5. Si la fila de `user` tenía columnas de overflow dañadas (p. ej. `AuthToken`, `SyncContinuationToken`), leer las columnas intactas (especialmente `UserID`, `UserKey`, `UserDisplayName`, `UserEmail`, `___DeviceID`, `RefreshToken`, `AuthType`, etc.) directamente del backup corrupto e insertarlas en `rebuilt.sqlite` con `Storefront='ES'` y `AnnotationsMigrated='true'`, dejando las dañadas en `NULL` para que el Kobo las refresque sin pedir inicio de sesión.
6. Corregir cualquier byte no UTF-8 residual en `content.___SyncTime` (si existiera).
7. Validar **obligatoriamente** antes de sobrescribir `D:\.kobo\KoboReader.sqlite`:
   - `PRAGMA integrity_check;` devuelve `[('ok',)]`.
   - Abrir con el propio `apsw` de `calibre-debug.exe` y consultar `content`, `Shelf`, `ShelfContent`, `user`, `Event`, `content_keys` sin errores.
8. Reemplazar `D:\.kobo\KoboReader.sqlite` y volver a ejecutar `PRAGMA integrity_check;` directamente en `D:\`.

---

## 8. Checklist rápido de verificación para agentes

- [ ] Calibre cerrado antes de tocar `metadata.db`, `%APPDATA%\calibre\` o ejecutar el backup.
- [ ] Existen las 3 bibliotecas: `C:\Calibre\Manu`, `C:\Calibre\Mama`, `C:\Calibre\Mar` (cada una con su `metadata.db`).
- [ ] En `C:\Calibre\Manu`, todos los libros están exclusivamente en formato `.epub`.
- [ ] Existen `#origen` (`enumeration`) y `#porcentaje` (`int`, `{0}%`) en `C:\Calibre\Manu`.
- [ ] `KOBOTOUCH` tiene `kepubify=True`, `collections_columns='#origen'`, `create_collections=True`, `delete_empty_collections=True`, `manage_collections=True`, `update_purchased_kepubs=False`.
- [ ] `manage_device_metadata='on_connect'` y `library_path='C:\Calibre\Manu'`.
- [ ] Plugins activos: `DeDRM`, `Obok DeDRM`, `Kobo Utilities`. Sin `KoboTouchExtended` ni restos de `DeACSM`.
- [ ] En el Kobo, `D:\.adds\ebiblio` y `D:\.adds\nm\ebiblio` no existen; `D:\.adds\nm\rotacion` y `D:\.adds\kobalt` siguen intactos.
- [ ] `C:\Calibre\backup_manu.ps1` sale con código `0` y actualiza `G:\Mi unidad\Backups\Calibre_Manu` y `G:\Mi unidad\Backups\catalogo_libros_manu.csv` (con `#origen` y `#porcentaje`).
- [ ] Acceso directo en el Escritorio apunta a `C:\Calibre\Respaldar_Manu.bat`.
