# Especificación reproducible: Calibre Multiusuario + Kobo (KEPUB 1:1) + Backup Google Drive

Este documento describe la arquitectura exacta, la configuración de Calibre, los plugins, los flujos operativos y los procedimientos de recuperación para reproducir este entorno desde cero en Windows (manualmente o mediante un agente de IA).

---

## 0. Archivos versionados en `backups/`

| Archivo | Propósito |
|---|---|
| `backups/SPEC.md` | Esta especificación reproducible completa. |
| `backups/setup_calibre.py` | Script Python idempotente para `calibre-debug.exe` que crea las 3 bibliotecas, `#origen`, `#porcentaje`, `KOBOTOUCH`, `gui.json` y el perfil `KoboUtilitiesPlugin` (`storeOnConnect=True` + backup automático). |
| `backups/backup_manu.ps1` | Script PowerShell (UTF-8 con BOM) de respaldo espejo `C:\Calibre\Manu` → Google Drive (`robocopy /MIR`) y exportación CSV. |
| `backups/Respaldar_Manu.bat` | Lanzador de doble clic para `C:\Calibre\backup_manu.ps1` (enlazado desde el Escritorio). |
| `backups/calibre-config/device_drivers_KOBOTOUCH.py.json` | Exportación limpia del controlador nativo `KOBOTOUCH`. |
| `backups/calibre-config/Kobo Utilities.json` | Exportación limpia de opciones de `Kobo Utilities` (incluye backup automático de `KoboReader.sqlite`). |
| `backups/kobo/rotacion` | Configuración de **NickelMenu** para rotar pantalla (`D:\.adds\nm\rotacion`). |
| `backups/kobo/kobo_ereader_conf_patch.ini` | Parche mínimo para `D:\.kobo\Kobo\Kobo eReader.conf` (`SideloadedMode=true`, manteniendo saltos UNIX LF). |

> **Qué NO se sube nunca a GitHub (por seguridad/privacidad):**
> - `dedrm.json` / `DeDRM.zip` / `Obok DeDRM.zip` (configuración/claves DRM locales).
> - `KoboReader.sqlite`, backups de BD del lector o `Kobo eReader.conf` completo (contienen `UserID`, `UserKey`, `RefreshToken`, `UserEmail` o datos de red/cuenta).
> - Archivos `.epub` / `.kepub.epub` ni `metadata.db` (van únicamente en el backup privado de Google Drive).

---

## 1. Objetivo y reglas de oro

1. **Separación multiusuario estricta:** Cada persona tiene su propia biblioteca local de Calibre (con su propia base de datos `metadata.db` y columnas personalizadas):
   - `C:\Calibre\Manu` — Biblioteca principal (trazabilidad completa, progreso de lectura y backup en Google Drive).
   - `C:\Calibre\Mama` — Biblioteca independiente (no contamina `Manu`, no entra en el backup de `Manu`).
   - `C:\Calibre\Mar` — Biblioteca independiente (vacía inicialmente).
2. **Bibliotecas activas estrictamente locales:** Nunca abrir una biblioteca de Calibre directamente desde una carpeta sincronizada en tiempo real por Google Drive. El respaldo se ejecuta solo cuando todos los procesos de Calibre están cerrados.
3. **Formato maestro único en `Manu`:** Almacenar únicamente archivos `.epub` limpios en el PC (sin duplicar `.kepub` ni `.mobi`). La conversión `.epub` → `.kepub.epub` se realiza **al vuelo** al enviar al Kobo.
4. **Calibre = verdad absoluta en colecciones (unidireccional Calibre → Kobo):** Solo la columna `#origen` genera colecciones en el Kobo (`delete_empty_collections = true`). Si se cambia un libro de colección en el Kobo por error, al reconectar a Calibre se corrige automáticamente.
5. **Kobo = verdad diaria en progreso de lectura (Kobo → Calibre automático):** La columna `#porcentaje` (`0`–`100`) se actualiza automáticamente al conectar el Kobo mediante **Kobo Utilities** (`storeOnConnect = true`). Al estrenar un Kobo nuevo, se restaura manualmente con *Store/Restore current bookmark → Restore*.
6. **Control total sobre libros comprados en Rakuten Kobo (`update_purchased_kepubs = false`):** Permite reemplazar los descargados de la tienda por la versión `.kepub.epub` sin DRM enviada desde Calibre para leer con **Kobalt** y mantener la colección `Rakuten` 1:1 sin duplicados.

---

## 2. Entorno y componentes

| Componente | Detalle |
|---|---|
| **SO** | Windows 11 Home (PowerShell 5.1) |
| **Calibre** | 9.13+ (`C:\Program Files\Calibre2\`). **KEPUB nativo integrado en `KOBOTOUCH`** (Calibre 8+): **NO instalar `KoboTouchExtended`** (obsoleto). |
| **Lector** | Kobo Clara Colour (montado en `D:\` al conectar por USB; `page_size=1024` nativo en `KoboReader.sqlite`) |
| **Software en el Kobo** | **NickelMenu** (solo `rotacion` en `D:\.adds\nm\rotacion`), **Kobalt** (`D:\.adds\kobalt`) y **`SideloadedMode=true`** en `[ApplicationPreferences]` de `D:\.kobo\Kobo\Kobo eReader.conf` (saltos LF; oculta Tienda/Descubrir, recomendaciones y fichas de la nube). Plugin **eBiblio eliminado** (`D:\.adds\ebiblio\` y `D:\.adds\nm\ebiblio`). |
| **Google Drive** | **Google Drive para escritorio** (`winget install --id Google.GoogleDrive --exact`), montado como unidad virtual (`G:\Mi unidad`). **No** activar copia de seguridad automática de carpetas del PC ni añadir `KOBOeReader` en Drive. |

> **¿Por qué Google Drive para escritorio + `robocopy /MIR` en vez de `rclone`?**
> El OAuth Client ID público compartido de `rclone` suele bloquear nuevas autorizaciones con `Error 403: rate_limit_exceeded`. Google Drive para escritorio evita tener que crear credenciales en Google Cloud y permite copias incrementales rápidas y seguras con `robocopy /MIR`.

---

## 3. Columnas personalizadas de `C:\Calibre\Manu`

| Lookup name | Nombre visible | Tipo | Configuración `display` | Uso |
|---|---|---|---|---|
| `#origen` | `Origen` | `enumeration` (`is_multiple=False`) | `{"enum_values": ["Físico", "Rakuten", "Biblioteca", "Dominio público", "Otras tiendas"], "enum_colors": [], "use_decorations": 0}` | Fuente única 1:1 para colecciones en el Kobo. |
| `#porcentaje` | `Leído (%)` | `int` (`is_multiple=False`) | `{"number_format": "{0}%"}` | Progreso de lectura (`0`–`100`). Sin columnas de ubicación ni última lectura para mantener el esquema limpio. |

### Estado verificado de `C:\Calibre\Manu` (21 libros, todos `.epub`, 100% con `#origen` y `#porcentaje`)
- **`Físico` (11):** *1984* (`100%`), *Rebelión en la granja* (`100%`), *Al sur de la frontera, al oeste del Sol* (`100%`), *Tokio blues* (`100%`), *La perla (ed. Edhasa)* (`100%`), *Muerte en las nubes* (`0%`), *La señora March* (`0%`), *Fuego en la garganta* (`0%`), *El portal de los dioses ferales (Carl el Mazmorrero 4)* (`100%`), *Los años de peregrinación del chico sin color* (`100%`), *Actos humanos* (`100%`).
- **`Biblioteca` (4):** *Crimen y castigo* (`5%`), *La metamorfosis* (`100%`), *Crónica de una muerte anunciada* (`100%`), *Las uvas de la ira* (`0%`).
- **`Dominio público` (1):** *De la Brevedad de la Vida* (`100%`).
- **`Rakuten` (5):** *La muerte de Ivan Illich* (`100%`), *El ojo de la novia frenopática* (`100%`), *El conde de Montecristo* (`100%`), *El juicio final de Carl* (`100%`), *El libro de cocina del anarquista de la mazmorra* (`100%`).
- **`Otras tiendas` (0):** disponible para futuras compras fuera de Rakuten (p. ej. La Casa del Libro, Lektu, etc.).
- **Pendiente de importar desde la tienda Kobo (GUI de Calibre / Obok):** *La mascarada del carnicero (Carl 5)*.

---

## 4. Plugins de Calibre

| Plugin | Versión | Estado / Uso |
|---|---|---|
| `DeDRM` | `10.0.9` | Activo (eliminación de DRM en importación desde PC). |
| `Obok DeDRM` | `10.0.9` | Activo (importación Kobo → Calibre de libros comprados descargados en el Kobo). |
| `Kobo Utilities` | `2.29.0` | Activo ([janlarres/kobo-utilities](https://github.com/janlarres/kobo-utilities/releases/latest)). Configurado con `storeOnConnect=True` sobre `#porcentaje` y backup automático de `KoboReader.sqlite` en `C:\Calibre\Kobo_DB_Backups` (últimas 5 copias). |
| `DeACSM` | — | **Eliminado** (restos inactivos borrados de `%APPDATA%\calibre\plugins\`). |
| `KoboTouchExtended` | — | **NO instalar** (obsoleto en Calibre 8/9+). |

### Instalación rápida de `Kobo Utilities` + setup completo
```powershell
# 1. Instalar plugin Kobo Utilities
$zip = "$env:TEMP\KoboUtilities-v2.29.0.zip"
Invoke-WebRequest -Uri "https://github.com/janlarres/kobo-utilities/releases/download/v2.29.0/KoboUtilities-v2.29.0.zip" -OutFile $zip -Headers @{"User-Agent"="setup"}
& "C:\Program Files\Calibre2\calibre-customize.exe" -a $zip
Remove-Item $zip -Force

# 2. Copiar configs portables (con Calibre cerrado)
Copy-Item ".\calibre-config\device_drivers_KOBOTOUCH.py.json" "$env:APPDATA\calibre\" -Force
New-Item -ItemType Directory -Path "$env:APPDATA\calibre\plugins" -Force | Out-Null
Copy-Item ".\calibre-config\Kobo Utilities.json" "$env:APPDATA\calibre\plugins\" -Force

# 3. Ejecutar script idempotente de setup
& "C:\Program Files\Calibre2\calibre-debug.exe" ".\setup_calibre.py"
```

---

## 5. Workflows operativos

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

### C. Progreso de lectura diario (automático)
- Cada vez que conectes el Kobo con `C:\Calibre\Manu` abierto, **Kobo Utilities** guarda automáticamente:
  1. Tu progreso de lectura real del Kobo en `#porcentaje` (`storeOnConnect = true`, sin preguntar).
  2. Una copia de seguridad de `KoboReader.sqlite` en `C:\Calibre\Kobo_DB_Backups` (conservando las 5 más recientes).

### D. Respaldo espejo a Google Drive (manual, tras cerrar Calibre)
- `C:\Calibre\backup_manu.ps1` + `C:\Calibre\Respaldar_Manu.bat` + acceso directo en el Escritorio (`Respaldar Calibre (Manu).lnk`).
- **No se ejecuta solo** (a propósito, para no copiar nunca `metadata.db` con Calibre abierto): al terminar en Calibre, ciérralo y haz doble clic en el acceso directo del Escritorio.
- Regenera `C:\Calibre\catalogo_libros_manu.csv` (`--fields "title,authors,#origen,#porcentaje,series"` — comillas obligatorias en PowerShell 5.1) y ejecuta `robocopy "C:\Calibre\Manu" "G:\Mi unidad\Backups\Calibre_Manu" /MIR /R:2 /W:2 /NP` (códigos `0`–`7` = éxito; `>= 8` = error).
- `backup_manu.ps1` debe guardarse siempre en **UTF-8 con BOM** para Windows PowerShell 5.1.

### E. Regla crítica de expulsión segura del Kobo
> **Usa siempre "Expulsar dispositivo" (en Calibre) o "Quitar hardware de forma segura" (en Windows) antes de desconectar el cable USB.**
> Desenchufar el Kobo en caliente mientras Windows o Calibre escriben en FAT32 provoca truncado de páginas en `KoboReader.sqlite` (`apsw.CorruptError: database disk image is malformed`).

---

## 6. Recuperación y mantenimiento

### A. Estrenar un Kobo nuevo (sin perder libros leídos)
1. Conectar el Kobo nuevo a Calibre (`C:\Calibre\Manu`) y enviar los libros (se crean `.kepub.epub` y colecciones `#origen` 1:1).
2. Expulsar de forma segura el Kobo para que importe los libros nuevos.
3. Volver a conectar el Kobo a Calibre.
4. Ejecutar **Kobo Utilities → Store/Restore current bookmark → Restore** (con *Percent read* marcado) para aplicar todos los valores de `#porcentaje`.

### B. Restaurar `C:\Calibre\Manu` desde Google Drive
1. Asegurarse de que Calibre está cerrado.
2. Copiar `G:\Mi unidad\Backups\Calibre_Manu` → `C:\Calibre\Manu`.
3. Abrir Calibre y comprobar integridad (*Biblioteca → Mantenimiento de la biblioteca → Comprobar biblioteca*).

### C. Reparar `D:\.kobo\KoboReader.sqlite` corrupto sin cerrar sesión
Si Calibre muestra `apsw.CorruptError: database disk image is malformed`:
1. Hacer copia de seguridad previa de `D:\.kobo\KoboReader.sqlite` (p. ej. `C:\Calibre\KoboReader_corrupt_backup_YYYYMMDD.sqlite`), o usar la última copia sana de `C:\Calibre\Kobo_DB_Backups`.
2. Ejecutar `sqlite3 <backup> .dump > dump.sql`.
3. Parchear duplicados en `Event` (`INSERT INTO Event VALUES(` → `INSERT OR IGNORE INTO Event VALUES(`).
4. **Anteponer `PRAGMA page_size = 1024; PRAGMA journal_mode = DELETE;`** al inicio de `dump.sql` (tamaño de página nativo de Kobo).
5. Reconstruir una BD nueva: `sqlite3 rebuilt.sqlite < dump.sql`.
6. Si la fila de `user` tenía columnas de overflow dañadas (`AuthToken`, `SyncContinuationToken`, etc.), copiar las columnas intactas (`UserID`, `UserKey`, `UserDisplayName`, `UserEmail`, `___DeviceID`, `RefreshToken`, `AuthType`, etc.) desde el backup con `Storefront='ES'` y `AnnotationsMigrated='true'`, dejando las dañadas en `NULL` para que el Kobo las refresque sin pedir inicio de sesión.
7. Corregir cualquier byte no UTF-8 residual en `content.___SyncTime` (si existiera).
8. Validar **obligatoriamente** antes de sobrescribir `D:\.kobo\KoboReader.sqlite`:
   - `PRAGMA integrity_check;` devuelve `[('ok',)]`.
   - `PRAGMA page_size;` = `1024` y `page_count * page_size == file_size`.
   - Abrir con `apsw` de `calibre-debug.exe` y consultar `content`, `Shelf`, `ShelfContent`, `user`, `Event`, `content_keys` sin errores.
9. Reemplazar `D:\.kobo\KoboReader.sqlite`, re-verificar integridad directamente en `D:\` y **expulsar siempre de forma segura**.

---

## 7. Checklist rápido de verificación para agentes

- [ ] Calibre cerrado antes de tocar `metadata.db`, `%APPDATA%\calibre\`, `D:\.kobo\KoboReader.sqlite` o ejecutar el backup.
- [ ] Existen las 3 bibliotecas: `C:\Calibre\Manu`, `C:\Calibre\Mama`, `C:\Calibre\Mar` (cada una con su `metadata.db`).
- [ ] En `C:\Calibre\Manu`, todos los libros están exclusivamente en formato `.epub` y tienen `#origen` y `#porcentaje` rellenos.
- [ ] `KOBOTOUCH` tiene `kepubify=True`, `collections_columns='#origen'`, `create_collections=True`, `delete_empty_collections=True`, `manage_collections=True`, `update_purchased_kepubs=False`.
- [ ] `KoboUtilitiesPlugin` en `Manu` tiene `percentReadColumn='#porcentaje'`, `storeOnConnect=True` y `backupEachCOnnection=True` hacia `C:\Calibre\Kobo_DB_Backups`.
- [ ] `manage_device_metadata='on_connect'` y `library_path='C:\Calibre\Manu'`.
- [ ] Plugins activos: `DeDRM`, `Obok DeDRM`, `Kobo Utilities`. Sin `KoboTouchExtended` ni restos de `DeACSM`.
- [ ] En el Kobo, `D:\.adds\ebiblio` y `D:\.adds\nm\ebiblio` no existen; `D:\.adds\nm\rotacion` y `D:\.adds\kobalt` siguen intactos; `SideloadedMode=true` está activo en `D:\.kobo\Kobo\Kobo eReader.conf` (LF); `PRAGMA integrity_check` de `D:\.kobo\KoboReader.sqlite` devuelve `ok` con `page_size=1024`.
- [ ] `C:\Calibre\backup_manu.ps1` sale con código `0` y actualiza `G:\Mi unidad\Backups\Calibre_Manu` y `G:\Mi unidad\Backups\catalogo_libros_manu.csv`.
- [ ] Acceso directo en el Escritorio apunta a `C:\Calibre\Respaldar_Manu.bat`.
