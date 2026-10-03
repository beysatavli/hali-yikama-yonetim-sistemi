const express = require('express');
const router = express.Router();
const userController = require('../controllers/userController');

router.get('/customers', (req, res) => userController.getCustomers(req, res));
router.get('/vendors', (req, res) => userController.getVendors(req, res));

module.exports = router;