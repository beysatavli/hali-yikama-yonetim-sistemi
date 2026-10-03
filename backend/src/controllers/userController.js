const userRepository = require('../repositories/userRepository');

class UserController {

    async getCustomers(req, res) {
        try {
            const customers = await userRepository.findAllCustomers();

            res.json({
                success: true,
                count: customers.length,
                data: customers
            });
        } catch (error) {
            res.status(500).json({
                success: false,
                error: error.message
            });
        }
    }

    async getVendors(req, res) {
        try {
            const vendors = await userRepository.findAllVendors();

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

    async createUser(req, res) {
        try {
            const userData = req.body;

            const newUser = await userRepository.create(userData);

            res.status(201).json({
                success: true,
                message: 'Kullanıcı başarıyla oluşturuldu.',
                data: newUser
            });
        } catch (error) {
            res.status(500).json({
                success: false,
                error: error.message
            });
        }
    }
}

module.exports = new UserController();