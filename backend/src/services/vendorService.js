const vendorRepository = require('../repositories/vendorRepository');

class VendorService {

    async getAllVendors() {
        return await vendorRepository.findAll();
    }

    async getVendorById(id) {
        const vendor = await vendorRepository.findById(id);

        if (!vendor) {
            throw new Error('Firma bulunamadı.');
        }

        return vendor;
    }

        async searchVendors(searchTerm) {
        if (!searchTerm || searchTerm.trim() === '') {
            return await vendorRepository.findAll();
        }

        return await vendorRepository.searchByName(searchTerm);
    }

    async getNearbyVendors(latitude, longitude) {
        const vendors = await vendorRepository.findAll();

        const userLatitude = Number(latitude);
        const userLongitude = Number(longitude);

        if (isNaN(userLatitude) || isNaN(userLongitude)) {
            throw new Error('Geçerli latitude ve longitude bilgisi gerekli.');
        }

        const toRadians = (degree) => degree * (Math.PI / 180);

        const calculateDistance = (lat1, lon1, lat2, lon2) => {
            const earthRadius = 6371;

            const dLat = toRadians(lat2 - lat1);
            const dLon = toRadians(lon2 - lon1);

            const a =
                Math.sin(dLat / 2) ** 2 +
                Math.cos(toRadians(lat1)) *
                Math.cos(toRadians(lat2)) *
                Math.sin(dLon / 2) ** 2;

            const c = 2 * Math.atan2(Math.sqrt(a), Math.sqrt(1 - a));

            return earthRadius * c;
        };

        return vendors
            .map(vendor => ({
                ...vendor,
                distance_km: Number(
                    calculateDistance(
                        userLatitude,
                        userLongitude,
                        vendor.latitude,
                        vendor.longitude
                    ).toFixed(2)
                )
            }))
            .sort((a, b) => a.distance_km - b.distance_km);
    }
}

module.exports = new VendorService();