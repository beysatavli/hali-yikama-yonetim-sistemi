const vendorService = require('../services/vendorService');

class VendorController {

    async getAllVendors(req, res) {
        try {
            const vendors = await vendorService.getAllVendors();

            res.json({
                success: true,
                count: vendors.length,
                data: vendors
            });
        } catch (error) {
            res.status(500).json({
                success: false,
                error: error.message
            });
        }
    }

    async getVendorById(req, res) {
        try {
            const vendor = await vendorService.getVendorById(req.params.id);

            res.json({
                success: true,
                data: vendor
            });
        } catch (error) {
            res.status(404).json({
                success: false,
                error: error.message
            });
        }
    }

    async searchVendors(req, res) {
        try {
            const vendors = await vendorService.searchVendors(req.query.q);

            res.json({
                success: true,
                count: vendors.length,
                data: vendors
            });
        } catch (error) {
            res.status(500).json({
                success: false,
                error: error.message
            });
        }
    }

    async getNearbyVendors(req, res) {
        try {
            const { latitude, longitude } = req.query;

            const vendors = await vendorService.getNearbyVendors(
                latitude,
                longitude
            );

            res.json({
                success: true,
                count: vendors.length,
                data: vendors
            });
        } catch (error) {
            res.status(400).json({
                success: false,
                error: error.message
            });
        }
    }
}

module.exports = new VendorController();