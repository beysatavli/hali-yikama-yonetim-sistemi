import 'order.dart';

class PassportEntry {
  final Order order;
  final String companyName;
  final int stainCount;
  final double? measuredSqm;
  final double? price;

  PassportEntry({
    required this.order,
    required this.companyName,
    required this.stainCount,
    required this.measuredSqm,
    required this.price,
  });

  factory PassportEntry.fromJson(Map<String, dynamic> json) {
    final inspections = json['inspections'] as List;
    final finalQuotes = (json['quotes'] as List)
        .where((quote) => quote['quote_type'] == 'final')
        .toList();

    return PassportEntry(
      order: Order(
        //each history entry has the order's id, firm id, status and date - not its item list
        id: json['order_id'] as int,
        vendorId: json['vendor_id'] as int,
        status: json['status'] as String,
        createdAt: json['created_at'] as String,
        items: [],
      ),
      companyName: json['company_name'] as String,
      stainCount: (json['stains'] as List)
          .length, //we only need to know how many stains there are
      measuredSqm: inspections.isEmpty
          ? null
          : (inspections.last['sqm'] as num?)?.toDouble(), //the facility can measure a carpet more than once, backends sends them oldest first, .last is the newest measurement
      price: finalQuotes.isEmpty
          ? null
          : (finalQuotes.first['carpet_total_amount'] as num)
                .toDouble(), //quotes come newest first, we want the final price
    );
  }
}
