const express = require('express');
const cors = require('cors');

const userRoutes = require('./src/routes/userRoutes');
const vendorRoutes = require('./src/routes/vendorRoutes');

const app = express();
const PORT = 8080;

app.use(cors());
app.use(express.json());

// Health check
app.get('/api/health', (req, res) => {
    res.json({
        status: 'ok',
        message: 'API Calisiyor!'
    });
});

// User routes
app.use('/api/users', userRoutes);

// Vendor routes
app.use('/api/vendors', vendorRoutes);

app.listen(PORT, () => {
    console.log(`🚀 Sunucu ${PORT} portunda başarıyla çalışıyor!`);
});