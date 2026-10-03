const express = require('express');
const router = express.Router();

const vendorController = require('../controllers/vendorController');

router.get('/', (req, res) =>
    vendorController.getAllVendors(req, res)
);

router.get('/search', (req, res) =>
    vendorController.searchVendors(req, res)
);

router.get('/nearby', (req, res) =>
    vendorController.getNearbyVendors(req, res)
);

router.get('/:id', (req, res) =>
    vendorController.getVendorById(req, res)
);

module.exports = router;