class AppUser {
  // user blueprint
  final int id;
  final String fullName;
  final String phoneNumber; // stored in string because they can start with 0 and you never do math with them
  final String? email; //either String or null, in dart String can't be empty
  final List<String>
  roles; // list of roles, because a user can have multiple roles

  AppUser({
    //curly braces are used to show the names of the parameters when calling the constructor
    required this.id,
    required this.fullName,
    required this.phoneNumber,
    this.email, // optional parameter
    required this.roles,
  });

  factory AppUser.fromJson(Map<String, dynamic> json) {
    //factory constructor creates an instance from a json object
    return AppUser(
      id: json['id'] as int,
      fullName: json['full_name'] as String,
      phoneNumber: json['phone_number'] as String,
      email: json['email'] as String?, // email is optional, so if the user enters no value email is declared null
      roles: List<String>.from(json['roles'] as List),
    );
  }

  bool get isCustomer => roles.contains('customer');
}
