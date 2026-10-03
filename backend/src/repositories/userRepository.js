class UserRepository {
  constructor() {
    this.users = [
      {
        id: 1,
        full_name: 'Beyza Tavlı',
        phone_number: '05551112233',
        email: 'beyza@example.com',
        role: 'customer',
        created_at: new Date()
      },
      {
        id: 2,
        full_name: 'Mis Halı Yıkama',
        phone_number: '05329998877',
        email: 'info@mishaliyikama.com',
        role: 'vendor',
        created_at: new Date()
      }
    ];
  }

  async findAllCustomers() {
    return this.users.filter(u => u.role === 'customer');
  }

  async findAllVendors() {
    return this.users.filter(u => u.role === 'vendor');
  }

  async create(userData) {
    const newUser = {
      id: this.users.length + 1,
      ...userData,
      role: userData.role || 'customer',
      created_at: new Date()
    };
    this.users.push(newUser);
    return newUser;
  }
}

module.exports = new UserRepository();