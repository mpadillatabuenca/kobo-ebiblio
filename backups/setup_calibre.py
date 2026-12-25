# -*- coding: utf-8 -*-
"""
Script idempotente de configuración para Calibre 9.x+ (Windows).
Ejecutar con Calibre CERRADO:
    "C:\Program Files\Calibre2\calibre-debug.exe" setup_calibre.py
"""
import json
import os
from calibre.db.backend import DB
from calibre.db.cache import Cache
from calibre.db.legacy import LibraryDatabase
from calibre.devices.kobo.driver import KOBOTOUCH
from calibre.utils.config import prefs

LIBRARIES = [
    r'C:\Calibre\Manu',
    r'C:\Calibre\Mama',
    r'C:\Calibre\Mar',
]
MANU_LIB = LIBRARIES[0]
KOBO_DB_BACKUPS = r'C:\Calibre\Kobo_DB_Backups'

# 1. Crear carpetas e inicializar bases de datos si no existen
os.makedirs(KOBO_DB_BACKUPS, exist_ok=True)
for lib_path in LIBRARIES:
    os.makedirs(lib_path, exist_ok=True)
    if not os.path.exists(os.path.join(lib_path, 'metadata.db')):
        c = Cache(DB(lib_path))
        c.init()
        c.close()
        print(f'INITIALIZED: {lib_path}')
    else:
        print(f'EXISTS: {lib_path}')

# 2. Crear columnas personalizadas #origen y #porcentaje en Manu
db = LibraryDatabase(MANU_LIB)
api = db.new_api
existing = api.field_metadata.custom_field_metadata()

ORIGEN_VALUES = ['Físico', 'Rakuten', 'Biblioteca', 'Dominio público', 'Otras tiendas']

if '#origen' not in existing:
    api.create_custom_column(
        label='origen',
        name='Origen',
        datatype='enumeration',
        is_multiple=False,
        display={
            'enum_values': ORIGEN_VALUES,
            'enum_colors': [],
            'use_decorations': 0,
        },
    )
    print('CREATED_COLUMN: #origen')
else:
    meta = existing['#origen']
    disp = dict(meta['display'])
    vals = list(disp.get('enum_values', []))
    missing = [v for v in ORIGEN_VALUES if v not in vals]
    if missing:
        vals.extend(missing)
        disp['enum_values'] = vals
        api.set_custom_column_metadata(meta['colnum'], display=disp)
        print(f'UPDATED_COLUMN: #origen (+{missing})')

if '#porcentaje' not in existing:
    api.create_custom_column(
        label='porcentaje',
        name='Leído (%)',
        datatype='int',
        is_multiple=False,
        display={'number_format': '{0}%'},
    )
    print('CREATED_COLUMN: #porcentaje')

db.close()

# 3. Preferencias de biblioteca para Kobo Utilities (progreso Kobo -> Calibre automático)
ku_lib_cfg = {
    'SchemaVersion': 1,
    'profiles': {
        'Default': {
            'forDevice': '*Any Device',
            'profileName': 'Default',
            'customColumnOptions': {
                'currentReadingLocationColumn': '',
                'lastReadColumn': '',
                'percentReadColumn': '#porcentaje',
                'ratingColumn': '',
                'restOfBookEstimateColumn': '',
                'timeSpentReadingColumn': '',
            },
            'storeOptionsStore': {
                'doNotStoreIfReopened': False,
                'promptToStore': False,
                'storeIfMoreRecent': False,
                'storeOnConnect': True,
            },
        }
    },
    'readingPositionChangesStore': {
        'selectBooksInLibrary': False,
        'updeateGoodreadsProgress': False,
    },
    'shelvesColumn': None,
}
db = LibraryDatabase(MANU_LIB)
db.prefs.set_namespaced('KoboUtilitiesPlugin', 'settings', ku_lib_cfg)
db.close()
print('CONFIGURED: KoboUtilitiesPlugin library settings (#porcentaje, storeOnConnect=True)')

# 4. Preferencias globales de Calibre
prefs['library_path'] = MANU_LIB
prefs['manage_device_metadata'] = 'on_connect'
print('CONFIGURED: global prefs (library_path, manage_device_metadata=on_connect)')

# 5. Controlador nativo KOBOTOUCH (KEPUB al vuelo + colecciones 1:1)
kcfg = KOBOTOUCH._config()
kcfg.set('kepubify', True)
kcfg.set('manage_collections', True)
kcfg.set('use_collections_columns', True)
kcfg.set('collections_columns', '#origen')
kcfg.set('create_collections', True)
kcfg.set('delete_empty_collections', True)
kcfg.set('update_device_metadata', True)
kcfg.set('update_purchased_kepubs', False)
print('CONFIGURED: KOBOTOUCH native driver')

# 6. Registrar las 3 bibliotecas en gui.json
cfg_dir = os.path.join(os.environ['APPDATA'], 'calibre')
gui_path = os.path.join(cfg_dir, 'gui.json')
if os.path.exists(gui_path):
    with open(gui_path, 'r', encoding='utf-8') as f:
        gui = json.load(f)
else:
    gui = {}

stats = gui.get('library_usage_stats', {})
stats = {k: v for k, v in stats.items() if k.replace('\\', '/').lower() != 'c:/libros'}
stats['C:/Calibre/Manu'] = max(stats.get('C:/Calibre/Manu', 0), 10)
stats['C:/Calibre/Mama'] = max(stats.get('C:/Calibre/Mama', 0), 2)
stats['C:/Calibre/Mar'] = max(stats.get('C:/Calibre/Mar', 0), 1)
gui['library_usage_stats'] = stats
with open(gui_path, 'w', encoding='utf-8') as f:
    json.dump(gui, f, indent=2, ensure_ascii=False)
print('CONFIGURED: gui.json library_usage_stats')

# 7. Backup automático de KoboReader.sqlite en Kobo Utilities.json (si el plugin ya creó el archivo)
ku_json_path = os.path.join(cfg_dir, 'plugins', 'Kobo Utilities.json')
if os.path.exists(ku_json_path):
    with open(ku_json_path, 'r', encoding='utf-8') as f:
        ku = json.load(f)
    ku.setdefault('backupOptionsStore', {})
    ku['backupOptionsStore']['backupEachCOnnection'] = True
    ku['backupOptionsStore']['backupDestDirectory'] = KOBO_DB_BACKUPS
    ku['backupOptionsStore']['backupCopiesToKeepSpin'] = 5
    with open(ku_json_path, 'w', encoding='utf-8') as f:
        json.dump(ku, f, indent=2, ensure_ascii=False)
    print('CONFIGURED: Kobo Utilities.json backupOptionsStore')
else:
    print('NOTE: Kobo Utilities.json not found yet (install plugin and open Calibre once, or copy backups/calibre-config/Kobo Utilities.json)')

print('SETUP_COMPLETE')
