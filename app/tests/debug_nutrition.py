"""Debug nutrition et produits."""
import sys
import os
sys.path.insert(0, 'app/backend')
os.environ['TOOL_DB_URL'] = 'sqlite:///C:/Users/Redstrom/Desktop/gertrude-1.22.39/app/tests/test_debug.db'
os.environ['TOOL_JWT_SECRET'] = 'test-secret-key-for-automated-tests'
os.environ['TOOL_BCRYPT_ROUNDS'] = '4'

from database import reset_engine, init_db
from main import app
from fastapi.testclient import TestClient

reset_engine()
init_db(force_reset=True)
client = TestClient(app)

# Login admin
r = client.post('/auth/login', json={'email':'assistante@outil.local','password':'admin123'})
print('LOGIN', r.status_code, r.text[:200])
if r.status_code != 200:
    sys.exit(1)
headers = {'Authorization': 'Bearer ' + r.json()['access_token']}

# Create product with nutrition
r = client.post('/api/products', json={
    'name':'Pates','unit':'g','quantity_in_stock':1000,'cmp_cents':1,
    'nutrition':{'energy_kcal':350,'proteins_g':12,'fat_g':1,'carbohydrates_g':72,'sugars_g':3,'salt_g':0,'fiber_g':3}
}, headers=headers)
print('CREATE', r.status_code, r.json())

# Get products
r = client.get('/api/products', headers=headers)
print('PRODUCTS', r.status_code, r.json()[:2])

# Create menu
r = client.post('/api/menus', json={
    'year':2026,'week':34,'entries':[{
        'day_of_week':1,'meals':[
            {'type':'Déjeuner','name':'Pates','ingredients':[
                {'product_id':1,'amount':200,'unit':'g'}
            ]}
        ]
    }]
}, headers=headers)
print('MENU', r.status_code, r.json())

# Nutrition
r = client.get('/api/menus/nutrition?year=2026&week=34&day_of_week=1', headers=headers)
print('NUTRITION', r.status_code, r.json())
