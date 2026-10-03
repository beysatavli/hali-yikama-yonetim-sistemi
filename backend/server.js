console.log('--- TEST 1: SERVER BASLADI ---');

const express = require('express');
console.log('--- TEST 2: EXPRESS YUKLENDI ---');

const cors = require('cors');
console.log('--- TEST 3: CORS YUKLENDI ---');

const app = express();
const PORT = 8080;

app.use(cors());
app.use(express.json());

app.get('/api/health', (req, res) => {
  res.json({ status: 'ok', message: 'API Calisiyor!' });
});

app.listen(PORT, () => {
  console.log(`🚀 Sunucu ${PORT} portunda başarıyla çalışıyor!`);
});