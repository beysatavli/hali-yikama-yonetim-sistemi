const vendors = [
    {
        id: 1,
        company_name: "Mis Halı Yıkama",
        address: "Dudullu, İstanbul",
        latitude: 41.0165,
        longitude: 29.1532,
        rating: 4.7,
        is_active: true
    },
    {
        id: 2,
        company_name: "Temiz Halı Yıkama",
        address: "Ümraniye, İstanbul",
        latitude: 41.0245,
        longitude: 29.1165,
        rating: 4.5,
        is_active: true
    },
    {
        id: 3,
        company_name: "Beyaz Halı Yıkama",
        address: "Çekmeköy, İstanbul",
        latitude: 41.0321,
        longitude: 29.1754,
        rating: 4.8,
        is_active: true
    }
];

class VendorRepository {

    async findAll() {
        return vendors.filter(vendor => vendor.is_active);
    }

    async findById(id) {
        return vendors.find(vendor => vendor.id === Number(id));
    }

    async searchByName(searchTerm) {
        return vendors.filter(vendor =>
            vendor.is_active &&
            vendor.company_name
                .toLowerCase()
                .includes(searchTerm.toLowerCase())
        );
    }
}

module.exports = new VendorRepository();