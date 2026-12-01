import 'dart:typed_data';

import 'package:flutter_test/flutter_test.dart';
import 'package:shared_preferences/shared_preferences.dart';
import 'package:frontend/main.dart';
import 'package:frontend/models/vendor.dart';
import 'package:frontend/screens/vendor_detail_screen.dart';
import 'package:material_ui/material_ui.dart';
import 'package:frontend/models/carpet.dart';
import 'package:frontend/screens/carpet_form_screen.dart';
import 'package:frontend/models/order.dart';
import 'package:frontend/models/appointment.dart';
import 'package:frontend/widgets/slot_picker.dart';
import 'package:frontend/models/quote.dart';
import 'package:frontend/screens/register_screen.dart';
import 'package:frontend/models/stain.dart';
import 'package:frontend/models/estimate.dart';
import 'package:frontend/models/passport.dart';
import 'package:frontend/models/evidence.dart';
import 'package:frontend/models/order_policy.dart';
import 'package:frontend/widgets/policy_card.dart';
import 'package:frontend/models/delivery_qr.dart';
import 'package:frontend/widgets/handoff_card.dart';
import 'package:frontend/models/feedback.dart';
import 'package:frontend/screens/review_form_screen.dart';
import 'package:frontend/models/app_notification.dart';
import 'package:frontend/models/user.dart';
import 'package:frontend/screens/profile_edit_screen.dart';
import 'package:frontend/screens/password_screen.dart';
import 'package:frontend/models/price.dart';
import 'package:frontend/models/vendor_search.dart';
import 'package:frontend/models/address.dart';
import 'package:frontend/widgets/quote_card.dart';
import 'package:frontend/models/ai_analysis.dart';
import 'package:frontend/models/campaign.dart';
import 'package:frontend/models/payment.dart';
import 'package:frontend/models/reorder.dart';
import 'package:frontend/models/reminder.dart';

void main() {
  testWidgets('app opens on the login screen', (WidgetTester tester) async {
    SharedPreferences.setMockInitialValues({});
    await tester.pumpWidget(const HaliApp());
    await tester.pumpAndSettle();

    expect(find.text('Giriş Yap'), findsOneWidget);
    expect(find.text('Telefon Numarası'), findsOneWidget);
  });

  test('Vendor.fromJson reads the backend fields', () {
    final vendor = Vendor.fromJson({
      'id': 1,
      'company_name': 'Kadikoy Temiz Hali',
      'description': null,
      'phone_number': '02161112233',
      'minimum_order_amount': 300,
      'estimated_service_days': 3,
    });

    expect(vendor.companyName, 'Kadikoy Temiz Hali');
    expect(vendor.minimumOrderAmount, 300.0); //num.toDouble()
    expect(vendor.description, null);
  });

  testWidgets('Vendor detail shows the company info', (
    WidgetTester tester,
  ) async {
    final vendor = Vendor(
      id: 1,
      companyName: 'Kadikoy Temiz Hali',
      phoneNumber: '02161112233',
      minimumOrderAmount: 300,
      estimatedServiceDays: 3,
    );

    await tester.pumpWidget(
      MaterialApp(home: VendorDetailScreen(vendor: vendor)),
    );

    expect(find.text('02161112233'), findsOneWidget);
    expect(find.text('300 TL'), findsOneWidget);
    expect(find.text('Min. sipariş'), findsOneWidget);
    expect(find.text('3 gün'), findsOneWidget);
    expect(find.text('Tahmini teslim'), findsOneWidget);
  });

  test('Carpet.fromJson handles a carpet without sizes', () {
    final carpet = Carpet.fromJson({
      'id': 5,
      'name': 'Salon halisi',
      'carpet_type_id': null,
      'width_m': null,
      'length_m': null,
      'sqm': null,
      'color': null,
    });

    expect(carpet.name, 'Salon halisi');
    expect(carpet.sqm, isNull);
  });

  testWidgets('carpet form calculates the area', (WidgetTester tester) async {
    await tester.pumpWidget(const MaterialApp(home: CarpetFormScreen()));

    await tester.enterText(find.byKey(const Key('width')), '2');
    await tester.enterText(find.byKey(const Key('length')), '3,5');
    await tester.pump();

    expect(find.text('Alan: 7.00 m²'), findsOneWidget);
  });

  test('Order.fromJson counts items and translates the status', () {
    final order = Order.fromJson({
      'id': 1,
      'vendor_id': 2,
      'status': 'pending',
      'created_at': '2026-11-10T14:30:00',
      'items': [
        {'id': 1, 'carpet_id': 5, 'declared_name': 'Salon'},
        {'id': 2, 'carpet_id': 6, 'declared_name': 'Yatak odasi'},
      ],
    });

    expect(order.itemCount, 2);
    expect(order.statusText, 'Sipariş alındı');
    expect(order.dateText, '10-11-2026 14:30');
  });

  test('PickupSlot shows a readable day and hour', () {
    final slot = TimeSlot(
      id: 1,
      slotType: 'pickup',
      startsAt: DateTime(2026, 11, 16, 10, 0),
      endsAt: DateTime(2026, 11, 16, 12, 0),
      remainingCapacity: 3,
    );

    expect(slot.dayText, '16 Kas Pzt');
    expect(slot.hourText, '10:00-12:00');
  });

  testWidgets('tapping a slot reports its id', (WidgetTester tester) async {
    int? picked;
    final slot = TimeSlot(
      id: 7,
      slotType: 'pickup',
      startsAt: DateTime(2026, 11, 16, 10, 0),
      endsAt: DateTime(2026, 11, 16, 12, 0),
      remainingCapacity: 3,
    );

    await tester.pumpWidget(
      MaterialApp(
        home: Scaffold(
          body: SlotPicker(
            slots: [slot],
            selectedId: null,
            onSelected: (id) => picked = id,
          ),
        ),
      ),
    );
    await tester.tap(find.byType(ChoiceChip));

    expect(picked, 7);
  });

  test('cancelled appointment is old history', () {
    final appointment = Appointment.fromJson({
      'id': 3,
      'time_slot_id': 7,
      'appointment_type': 'pickup',
      'status': 'cancelled',
      'proposal_source': 'vendor',
    });

    expect(appointment.isActive, false);
    expect(appointment.statusText, 'İptal edildi');
    expect(appointment.sourceText, 'Firma önerisi');
  });

  test('quote reads items, total and decision', () {
    final quote = Quote.fromJson({
      'id': 1,
      'quote_type': 'final',
      'status': 'sent',
      'note': null,
      'total_amount': 1018.0,
      'decision': null,
      'items': [
        {
          'description': 'Salon halisi yikama',
          'pricing_unit': 'per_sqm',
          'quantity': 6.2,
          'unit_price': 140.0,
          'line_total': 868.0,
        },
        {
          'description': 'Leke cikarma',
          'pricing_unit': 'per_stain',
          'quantity': 1.0,
          'unit_price': 150.0,
          'line_total': 150.0,
        },
      ],
    });

    expect(quote.isSentFinal, true);
    expect(quote.decision, null);
    expect(quote.items[0].amountText, '6.2 m² x 140 TL');
    expect(formatPrice(quote.totalAmount), '1018 TL');
    expect(formatPrice(778.1), '778.10 TL');
  });
  testWidgets('register form checks the fields', (WidgetTester tester) async {
    await tester.pumpWidget(const MaterialApp(home: RegisterScreen()));

    await tester.ensureVisible(find.text('Kayıt Ol'));
    await tester.pump();
    await tester.tap(find.text('Kayıt Ol'));
    await tester.pump();
    expect(find.text('Ad soyad en az 2 harf olmalı.'), findsOneWidget);
    expect(find.text('Geçerli bir telefon numarası girin.'), findsOneWidget);

    await tester.enterText(find.byType(TextFormField).at(3), 'gizli123');
    await tester.enterText(find.byType(TextFormField).at(4), 'gizli124');
    await tester.ensureVisible(find.text('Kayıt Ol'));
    await tester.pump();
    await tester.tap(find.text('Kayıt Ol'));
    await tester.pump();
    expect(find.text('Şifreler aynı değil.'), findsOneWidget);
  });

  test('order status decides which appointment can be booked', () {
    expect(bookingTypeFor('pending'), 'pickup');
    expect(bookingTypeFor('price_rejected'), 'return');
    expect(bookingTypeFor('ready_for_delivery'), 'delivery');
    expect(bookingTypeFor('washing'), null);
  });

  test('stain shows its type and details', () {
    stainTypes = [const StainType(2, 'Kahve')];
    final stain = Stain.fromJson({
      'id': 1,
      'stain_type_id': 2,
      'custom_type_name': null,
      'quantity': 2,
      'severity': 'heavy',
      'position_description': 'sol kose',
    });

    expect(stain.typeName, 'Kahve');
    expect(stain.detailText, '2 adet  •  Yoğun  •  sol kose');
  });

  test('price estimate reads the backend text amounts', () {
    final estimate = PriceEstimate.fromJson({
      'total_amount': '840.00',
      'conditional_return_fee': '75.00',
      'preview_token': 'abc',
      'warnings': [
        {'code': 'final_inspection_required', 'message': 'Bu ön fiyattır.'},
      ],
      'items': [
        {
          'description': 'Makine Halisi yıkama',
          'line_total': '570.00',
          'item_index': 0,
        },
        {
          'description': 'İstanbul / Kadıköy alım',
          'line_total': '50.00',
          'item_index': null,
        },
      ],
    });

    expect(estimate.total, 840);
    expect(estimate.lines.length, 2);
    expect(estimate.lines[1].itemIndex, null);
    expect(estimate.warnings.first, 'Bu ön fiyattır.');
  });

  test('finished orders do not count as ongoing', () {
    Order order(String status) => Order.fromJson({
      'id': 1,
      'vendor_id': 1,
      'status': status,
      'created_at': '2026-11-10T14:30:00',
      'items': [],
    });

    expect(order('pending').isFinished, false);
    expect(order('awaiting_payment').isFinished, false);
    expect(order('delivered').isFinished, true);
    expect(order('cancelled').isFinished, true);
  });

  test('passport entry reads one wash of the carpet', () {
    final entry = PassportEntry.fromJson({
      'order_id': 7,
      'vendor_id': 1,
      'status': 'delivered',
      'created_at': '2026-11-10T22:17:41+03:00',
      'company_name': 'Kadıköy Temiz Halı',
      'stains': [{}, {}],
      'inspections': [
        {'sqm': 5.8},
        {'sqm': 6.1},
      ],
      'quotes': [
        {'quote_type': 'final', 'carpet_total_amount': 610.0},
        {'quote_type': 'estimate', 'carpet_total_amount': 570.0},
      ],
    });

    expect(entry.order.id, 7);
    expect(entry.order.statusText, 'Teslim edildi');
    expect(entry.stainCount, 2);
    expect(entry.measuredSqm, 6.1);
    expect(entry.price, 610);
  });

  test('carpets without is_active count as active', () {
    expect(Carpet.fromJson({'id': 1, 'name': 'Salon'}).isActive, true);
    expect(
      Carpet.fromJson({'id': 1, 'name': 'Salon', 'is_active': false}).isActive,
      false,
    );
  });

  test('evidence reads photos and damages', () {
    final evidence = CarpetEvidence.fromJson({
      'photos': [
        {
          'id': 3,
          'phase': 'after',
          'caption': null,
          'content_url': '/api/evidence/photos/3/content',
        },
      ],
      'damages': [
        {
          'id': 5,
          'source': 'facility',
          'damage_type': 'burn',
          'severity': null,
          'position_description': 'sol kenar',
          'description': 'Küçük yanık',
        },
      ],
      'stains': [],
      'links': [],
    });

    expect(evidence.photos.first.phaseText, 'Yıkama sonrası');
    expect(evidence.damages.first.typeName, 'Yanık');
    expect(evidence.damages.first.detailText, 'sol kenar  •  Küçük yanık');
    expect(evidence.damages.first.sourceText, 'Firma tespit etti');
  });

  test('a damage draft leaves out the empty fields', () {
    final draft = DamageDraft(
      type: 'tear',
      severity: null,
      position: null,
      description: 'Kenarı yırtık',
    );

    expect(draft.toJson(), {
      'damage_type': 'tear',
      'description': 'Kenarı yırtık',
    });
  });

  test('image type comes from the first bytes', () {
    Uint8List file(List<int> start) =>
        Uint8List.fromList([...start, ...List.filled(20, 0)]);

    expect(imageMimeType(file([0xFF, 0xD8])), 'image/jpeg');
    expect(imageMimeType(file([0x89, 0x50])), 'image/png');
    expect(imageMimeType(file('RIFF0000WEBP'.codeUnits)), 'image/webp');
    expect(imageMimeType(file('%PDF'.codeUnits)), null);
  });

  Map<String, dynamic> policyJson({bool accepted = false, String? decision}) =>
      {
        'terms': {'version': 'v1', 'text': 'Koşullar', 'accepted': accepted},
        'photo_storage': {
          'version': 'v1',
          'text': 'Fotoğraf metni',
          'decision': decision,
        },
        'ai_analysis': {'version': 'v1', 'text': 'AI metni', 'decision': null},
      };

  test('photos are allowed only after the customer says yes', () {
    bool allowed(String? decision) =>
        OrderPolicies.fromJson(policyJson(decision: decision)).photoAllowed;

    expect(allowed(null), false);
    expect(allowed('withdrawn'), false);
    expect(allowed('granted'), true);
  });

  testWidgets('policy card reports what the customer taps', (tester) async {
    var accepted = false;
    bool? photo;
    await tester.pumpWidget(
      MaterialApp(
        home: Scaffold(
          body: PolicyCard(
            policies: OrderPolicies.fromJson(policyJson()),
            busy: false,
            onAcceptTerms: () => accepted = true,
            onPhotoChanged: (value) => photo = value,
            onAiChanged: (value) {},
          ),
        ),
      ),
    );

    await tester.tap(find.text('Okudum, kabul ediyorum'));
    await tester.tap(find.byType(Switch).first);

    expect(accepted, true);
    expect(photo, true);
  });

  test('an order can be cancelled only before pickup', () {
    Order order(String status) => Order.fromJson({
      'id': 1,
      'vendor_id': 1,
      'status': status,
      'created_at': '2026-11-10T14:30:00',
      'items': [],
    });

    expect(order('pickup_scheduled').isBeforePickup, true);
    expect(order('picked_up').isBeforePickup, false);
    expect(order('quality_control').statusText, 'Kalite kontrolde');
  });

  Order handoffOrder(String status) => Order.fromJson({
    'id': 1,
    'vendor_id': 1,
    'status': status,
    'created_at': '2026-11-10T14:30:00',
    'items': [
      {'id': 8, 'carpet_id': 3, 'declared_name': 'Salon'},
    ],
  });

  test('only travelling orders wait for a handoff', () {
    expect(handoffOrder('out_for_delivery').handoffType, 'delivery');
    expect(handoffOrder('returning').handoffType, 'return');
    expect(handoffOrder('delivered').handoffType, null);
  });

  test('delivery code counts down and stops at zero', () {
    final qr = DeliveryQr.fromJson({
      'qr_payload': 'abc',
      'expires_at': '2026-11-25T10:05:00Z',
    });

    expect(qr.secondsLeft(DateTime.utc(2026, 11, 25, 10, 4)), 60);
    expect(qr.secondsLeft(DateTime.utc(2026, 11, 25, 10, 6)), 0);
  });

  testWidgets('handoff card changes when the courier is done', (tester) async {
    OrderItem? shown;
    var confirmed = false;
    Widget card(bool courierDone) => MaterialApp(
      home: Scaffold(
        body: HandoffCard(
          order: handoffOrder('out_for_delivery'),
          courierDone: courierDone,
          busy: false,
          onShowQr: (item) => shown = item,
          onConfirm: () => confirmed = true,
        ),
      ),
    );

    await tester.pumpWidget(card(false));
    expect(find.text('Teslim aldım'), findsNothing);
    await tester.tap(find.text('Salon'));
    expect(shown?.id, 8);

    await tester.pumpWidget(card(true));
    expect(find.text('Salon'), findsNothing);
    await tester.tap(find.text('Teslim aldım'));
    expect(confirmed, true);
  });

  test('average rating ignores vendors without reviews', () {
    Review review(int rating) => Review.fromJson({
      'rating': rating,
      'review_text': null,
      'created_at': '2026-11-25T10:00:00Z',
    });

    expect(averageRating([]), null);
    expect(averageRating([review(5), review(4)]), 4.5);
  });

  test('complaint shows its topic and status in Turkish', () {
    final complaint = Complaint.fromJson({
      'id': 1,
      'category': 'late_delivery',
      'description': 'İki gün gecikti',
      'status': 'under_review',
      'resolution': null,
    });

    expect(complaint.categoryText, 'Geç teslimat');
    expect(complaint.statusText, 'İnceleniyor');
    expect(complaint.toJson(), {
      'category': 'late_delivery',
      'description': 'İki gün gecikti',
    });
  });

  testWidgets('a review needs at least one star', (tester) async {
    await tester.pumpWidget(const MaterialApp(home: ReviewFormScreen()));

    FilledButton button() => tester.widget(find.byType(FilledButton));
    expect(button().onPressed, null);

    await tester.tap(find.byIcon(Icons.star_outline).at(3));
    await tester.pump();

    expect(find.byIcon(Icons.star), findsNWidgets(4));
    expect(button().onPressed, isNotNull);
  });

  test('notification says how long ago it came', () {
    final notification = AppNotification.fromJson({
      'id': 1,
      'order_id': 4,
      'notification_type': 'quote',
      'title': 'Kesin teklif hazır',
      'message': 'Ayrıntıları sipariş ekranından inceleyebilirsiniz.',
      'is_read': false,
      'created_at': '2026-11-25T10:00:00Z',
    });

    expect(
      notification.agoText(DateTime.utc(2026, 11, 25, 10, 0, 30)),
      'Az önce',
    );
    expect(
      notification.agoText(DateTime.utc(2026, 11, 25, 10, 5)),
      '5 dk önce',
    );
    expect(notification.agoText(DateTime.utc(2026, 11, 25, 13)), '3 saat önce');
    expect(notification.agoText(DateTime.utc(2026, 11, 27, 11)), '2 gün önce');
  });

  testWidgets('profile form starts with the current values', (tester) async {
    final user = AppUser(
      id: 1,
      fullName: 'Ayşe Yılmaz',
      phoneNumber: '05551112233',
      roles: ['customer'],
    );
    await tester.pumpWidget(MaterialApp(home: ProfileEditScreen(user: user)));
    expect(find.text('Ayşe Yılmaz'), findsOneWidget);

    await tester.enterText(find.byType(TextFormField).at(2), 'yanlis');
    await tester.ensureVisible(find.text('Kaydet'));
    await tester.pump();
    await tester.tap(find.text('Kaydet'));
    await tester.pump();
    expect(find.text('Geçerli bir e-posta girin.'), findsOneWidget);
  });

  testWidgets('password form compares the two new passwords', (tester) async {
    await tester.pumpWidget(const MaterialApp(home: PasswordScreen()));

    await tester.enterText(find.byType(TextFormField).at(1), 'yeni1234');
    await tester.enterText(find.byType(TextFormField).at(2), 'yeni1235');
    await tester.ensureVisible(find.text('Şifreyi Değiştir'));
    await tester.pump();
    await tester.tap(find.text('Şifreyi Değiştir'));
    await tester.pump();

    expect(find.text('Mevcut şifrenizi yazın.'), findsOneWidget);
    expect(find.text('Şifreler aynı değil.'), findsOneWidget);
  });

  test('search sends only the chosen filters', () {
    final filters = VendorFilters()
      ..text = '  kadıköy '
      ..onlyAvailable = true;

    expect(filters.toQuery(), {
      'limit': '100',
      'sort_by': 'company_name',
      'sort_order': 'asc',
      'q': 'kadıköy',
      'available_pickup': 'true',
    });
  });

  test('price filter and sort need a carpet type', () {
    final filters = VendorFilters()
      ..maxPrice = 100
      ..sort = 'price_per_sqm';
    expect(filters.toQuery()['max_price_per_sqm'], null);
    expect(filters.toQuery()['sort_by'], 'company_name');

    filters.carpetType = CarpetType(id: 1, name: 'Makine Halısı');
    expect(filters.toQuery()['max_price_per_sqm'], '100.0');
    expect(filters.toQuery()['sort_by'], 'price_per_sqm');
  });

  test('search result shows what is known about the firm', () {
    final result = VendorResult.fromJson({
      'id': 1,
      'company_name': 'Kadıköy Temiz Halı',
      'phone_number': '02161112233',
      'minimum_order_amount': 300,
      'estimated_service_days': 3,
      'price_per_sqm': 95,
      'next_available_pickup': null,
      'average_rating': 4.5,
      'review_count': 2,
    });

    expect(result.detailText, '95 TL / m²  •  Min. 300 TL  •  3 gün');
    expect(result.ratingText, '4.5 (2)');
    expect(result.pickupText, 'Uygun alım saati yok');
  });

  test('an order copies the address without its book details', () {
    final address = Address.fromJson({
      'id': 3,
      'title': 'Ev',
      'recipient_name': 'Ayşe Yılmaz',
      'recipient_phone': '05551112233',
      'city_id': 1,
      'city_name': 'İstanbul',
      'district_id': 3,
      'district_name': 'Kadıköy',
      'neighborhood': 'Moda',
      'address_line': 'Bahariye Cd. 5',
      'directions': null,
      'is_default': true,
    });

    expect(address.fullText, 'Moda, Bahariye Cd. 5\nKadıköy / İstanbul');
    expect(address.toOrderJson(), {
      'recipient_name': 'Ayşe Yılmaz',
      'recipient_phone': '05551112233',
      'city_name': 'İstanbul',
      'district_name': 'Kadıköy',
      'neighborhood': 'Moda',
      'address_line': 'Bahariye Cd. 5',
    });
  });

  test('stains and damages can be counted by their linked photos', () {
    final evidence = CarpetEvidence.fromJson({
      'photos': [],
      'stains': [
        {
          'id': 4,
          'custom_type_name': null,
          'stain_type_name': 'Kahve',
          'source': 'customer',
        },
      ],
      'damages': [
        {
          'id': 4,
          'source': 'facility',
          'damage_type': 'tear',
          'severity': null,
          'position_description': null,
          'description': 'Kenar yırtık',
        },
      ],
      'links': [
        {'photo_id': 1, 'stain_id': 4, 'damage_id': null},
        {'photo_id': 2, 'stain_id': 4, 'damage_id': null},
      ],
    });

    final stain = evidence.observations.first;
    final damage = evidence.observations.last;
    expect(stain.label, 'Kahve');
    expect(evidence.photoCount(stain), 2);
    expect(damage.label, 'Yırtık');
    expect(evidence.photoCount(damage), 0);
  });

  testWidgets('estimate card shows no decision buttons', (tester) async {
    final quote = Quote.fromJson({
      'id': 1,
      'quote_type': 'estimate',
      'status': 'sent',
      'note': null,
      'items': [],
      'total_amount': 840,
      'decision': null,
    });
    await tester.pumpWidget(
      MaterialApp(
        home: Scaffold(
          body: QuoteCard(
            quote: quote,
            title: 'Ön Fiyat',
            canDecide: false,
            busy: false,
            onAccept: () {},
            onReject: () {},
          ),
        ),
      ),
    );

    expect(find.text('Ön Fiyat'), findsOneWidget);
    expect(find.text('840 TL'), findsOneWidget);
    expect(find.text('Onayla'), findsNothing);
  });

  test('AI analysis explains its result to the customer', () {
    AiAnalysis analysis(Map<String, dynamic> result, {String? status}) =>
        AiAnalysis.fromJson({
          'id': 1,
          'status': status ?? 'succeeded',
          'raw_result': result,
          'error_message': status == null ? null : 'Hizmet yanıt vermedi.',
        });

    final found = analysis({
      'image_usable': true,
      'findings': [
        {'kind': 'stain', 'label': 'Kahve lekesi', 'confidence': 0.82},
      ],
    });
    expect(found.summary, '1 bulgu');
    expect(found.findings.first.text, 'Leke: Kahve lekesi  •  %82');

    expect(
      analysis({'image_usable': false, 'findings': []}).summary,
      'Fotoğraf incelenemedi, daha net çekin.',
    );
    expect(analysis({}, status: 'failed').summary, 'Hizmet yanıt vermedi.');
  });

  test('order history and recommendations read the backend fields', () {
    final change = StatusChange.fromJson({
      'new_status': 'picked_up',
      'changed_at': '2026-11-27T09:05:00Z',
    });
    expect(orderStatusNames[change.status], 'Halılar teslim alındı');
    expect(VendorFilters().sort, 'recommended');
    expect(VendorFilters().toQuery()['sort_by'], 'company_name');
  });

  test('campaigns and payments read money sent as text', () {
    final campaign = Campaign.fromJson({
      'id': 3,
      'name': 'Kış İndirimi',
      'description': null,
      'discount_type': 'percentage',
      'discount_value': '10.00',
      'minimum_order_amount': '500.00',
      'ends_at': '2026-12-31T12:00:00Z',
    });
    expect(campaign.discountText, '%10 indirim');
    expect(campaign.conditionText, 'En az 500 TL  •  Son gün 31.12.2026');

    final preview = CampaignPreview.fromJson({
      'base_amount': '1200.00',
      'discount_amount': '120.00',
      'projected_total_amount': '1080.00',
    });
    expect(preview.acceptJson(CampaignChoice(code: 'KIS10')), {
      'campaign_code': 'KIS10',
      'expected_total_amount': '1080.00',
    });

    final payment = Payment.fromJson({
      'amount': '1080.00',
      'currency': 'TRY',
      'status': 'succeeded',
      'paid_at': '2026-11-28T09:00:00Z',
    });
    expect(payment.statusText, 'Ödendi');
    expect(payment.detailText, '1080 TL  •  28.11.2026');
  });

  testWidgets('quote card offers campaigns and shows the discount', (
    tester,
  ) async {
    var opened = false;
    final quote = Quote.fromJson({
      'id': 2,
      'quote_type': 'final',
      'status': 'sent',
      'note': null,
      'items': [],
      'total_amount': 1080,
      'campaign_discount_amount': 120,
      'decision': null,
    });
    await tester.pumpWidget(
      MaterialApp(
        home: Scaffold(
          body: QuoteCard(
            quote: quote,
            canDecide: true,
            busy: false,
            onAccept: () {},
            onReject: () {},
            onCampaign: () => opened = true,
          ),
        ),
      ),
    );

    expect(find.text('-120 TL'), findsOneWidget);
    await tester.tap(find.text('Kampanya kullan'));
    expect(opened, true);
  });

  test('a review can carry the firm reply', () {
    final review = Review.fromJson({
      'rating': 4,
      'review_text': 'Güzel',
      'created_at': '2026-11-25T10:00:00Z',
      'reply': {'body': 'Teşekkür ederiz!'},
    });
    expect(review.reply, 'Teşekkür ederiz!');
  });

  test('reorder draft keeps carpets, extras and what was left out', () {
    final draft = ReorderDraft.fromJson({
      'source_order_id': 7,
      'vendor_id': 1,
      'items': [
        {
          'carpet_id': 4,
          'name': 'Salon',
          'extra_service_ids': [2],
          'unavailable_extra_service_ids': [],
        },
      ],
      'archived_carpet_ids': [],
    });
    expect(draft.vendorId, 1);
    expect(draft.extrasByCarpet, {
      4: [2],
    });
    expect(draft.hasSkipped, false);

    final withArchived = ReorderDraft.fromJson({
      'vendor_id': 1,
      'items': [],
      'archived_carpet_ids': [9],
    });
    expect(withArchived.hasSkipped, true);
  });

  test('AI suggestion can fill the carpet card', () {
    final analysis = AiAnalysis.fromJson({
      'id': 4,
      'status': 'succeeded',
      'error_message': null,
      'raw_result': {
        'image_usable': true,
        'findings': [
          {
            'kind': 'stain',
            'label': 'Kahve lekesi',
            'confidence': 0.82,
            'severity': 'heavy',
          },
        ],
        'carpet_type': {'label': 'Yün', 'code': 'wool', 'confidence': 0.74},
        'texture': {'label': 'Kısa havlı'},
      },
    });
    expect(analysis.id, 4);
    expect(analysis.typeCode, 'wool');
    expect(analysis.texture, 'Kısa havlı');
    expect(analysis.hasSuggestion, true);
    expect(analysis.findings.first.text, 'Leke: Kahve lekesi (yoğun)  •  %82');

    final blurry = AiAnalysis.fromJson({
      'id': 5,
      'status': 'succeeded',
      'error_message': null,
      'raw_result': {'image_usable': false, 'findings': []},
    });
    expect(blurry.hasSuggestion, false);
  });

  test('reviews carry criterion stars and photos', () {
    final review = Review.fromJson({
      'rating': 4,
      'review_text': null,
      'created_at': '2026-11-29T10:00:00Z',
      'reply': null,
      'criterion_ratings': [
        {'criterion': 'cleaning_quality', 'rating': 5},
        {'criterion': 'staff', 'rating': 3},
      ],
      'photos': [
        {'id': 8, 'content_url': '/api/review-photos/8/content'},
      ],
    });
    expect(review.criteriaText, 'Temizlik 5/5  •  Personel 3/5');
    expect(review.photoIds, [8]);

    final draft = ReviewDraft(rating: 4, text: null, criteria: {'staff': 3});
    expect(draft.toJson(), {
      'rating': 4,
      'criterion_ratings': [
        {'criterion': 'staff', 'rating': 3},
      ],
    });
  });

  test('maintenance reminder reads its plan', () {
    final reminder = MaintenanceReminder.fromJson({
      'id': 1,
      'carpet_id': 4,
      'interval_months': 6,
      'next_reminder_at': '2027-06-01T10:00:00+03:00',
      'last_notification_id': null,
      'is_active': true,
      'updated_at': '2026-11-30T10:00:00+03:00',
    });
    expect(reminder.intervalMonths, 6);
    expect(reminder.isActive, true);
    expect(reminder.nextText, '1.6.2027');
  });

  test('featured firms, paid passport entries and payment keys', () {
    final vendor = Vendor.fromJson({
      'id': 2,
      'company_name': 'Parlak Halı',
      'phone_number': '05550000000',
      'minimum_order_amount': 250,
      'is_featured': true,
    });
    expect(vendor.isFeatured, true);

    final entry = PassportEntry.fromJson({
      'order_id': 7,
      'vendor_id': 2,
      'status': 'delivered',
      'created_at': '2026-11-20T10:00:00Z',
      'company_name': 'Parlak Halı',
      'inspections': [],
      'quotes': [],
      'stains': [],
      'order_payments': [
        {'amount': '1200.00', 'currency': 'TRY', 'status': 'failed'},
        {'amount': '1200.00', 'currency': 'TRY', 'status': 'succeeded'},
      ],
    });
    expect(entry.paidAmount, 1200);

    final key = newRequestKey();
    expect(
      RegExp(
        r'^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$',
      ).hasMatch(key),
      true,
    );
    expect(newRequestKey() == key, false);
  });

  test('estimate terms and review ids', () {
    final estimate = PriceEstimate.fromJson({
      'total_amount': '500.00',
      'conditional_return_fee': '0.00',
      'preview_token': 'abc',
      'warnings': [],
      'items': [],
      'service_terms': {'version': 'estimate-2026-11-29', 'text': 'Koşullar'},
    });
    expect(estimate.termsVersion, 'estimate-2026-11-29');
    expect(estimate.termsText, 'Koşullar');

    final review = Review.fromJson({
      'id': 12,
      'rating': 4,
      'review_text': null,
      'created_at': '2026-11-20T10:00:00Z',
    });
    expect(review.id, 12);
  });

  test('order items read the tracking code and stain treatment', () {
    final item = OrderItem.fromJson({
      'id': 5,
      'carpet_id': 2,
      'declared_name': 'Salon',
      'tracking_code': '3f2a9c1e-7b4d-4e2a-9f10-2c6d8e5a1b03',
      'stain_treatment_requested': true,
    });
    expect(item.stainTreatment, true);
    expect(item.shortCode, '3F2A9C1E');
    expect(
      item.trackingQr,
      'hali-yikama:order-item:3f2a9c1e-7b4d-4e2a-9f10-2c6d8e5a1b03',
    );

    final old = OrderItem.fromJson({
      'id': 6,
      'carpet_id': 3,
      'declared_name': 'Hol',
    });
    expect(old.trackingCode, null);
    expect(old.stainTreatment, false);
  });
}
