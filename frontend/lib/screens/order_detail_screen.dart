import 'package:material_ui/material_ui.dart';

import '../models/ai_analysis.dart';
import '../models/appointment.dart';
import '../models/campaign.dart';
import '../models/feedback.dart';
import '../models/order.dart';
import '../models/order_policy.dart';
import '../models/payment.dart';
import '../models/quote.dart';
import '../models/stain.dart';
import '../services/api_service.dart';
import '../widgets/campaign_list.dart';
import '../widgets/handoff_card.dart';
import '../theme.dart';
import '../widgets/policy_card.dart';
import '../widgets/quote_card.dart';
import 'carpet_evidence_screen.dart';
import 'complaint_form_screen.dart';
import 'delivery_qr_screen.dart';
import 'order_form_screen.dart';
import 'quote_evidence_screen.dart';
import 'review_form_screen.dart';
import 'stain_form_screen.dart';
import '../widgets/slot_picker.dart';
import '../widgets/tracking_qr_dialog.dart';
import '../widgets/order_chain.dart';
import '../widgets/soft.dart';

class OrderDetailScreen extends StatefulWidget {
  final Order order;

  const OrderDetailScreen({super.key, required this.order});

  @override
  State<OrderDetailScreen> createState() => _OrderDetailScreenState();
}

class _OrderDetailScreenState extends State<OrderDetailScreen> {
  late Order _order;
  List<Appointment> _appointments = [];
  List<TimeSlot> _slots = [];
  List<Quote> _quotes = [];
  Map<int, List<Stain>> _stains = {};
  OrderPolicies? _policies;
  Payment? _payment;
  List<StatusChange> _history = [];
  List<Complaint> _complaints = [];
  bool _reviewed = false;
  int? _selectedSlotId;
  bool _loading = true;
  bool _busy = false;
  bool _showAllHistory = false;
  String? _paymentKey;
  String? _error;

  @override
  void initState() {
    super.initState();
    _order = widget.order;
    _load();
  }

  Future<void> _load() async {
    try {
      await api.loadStainTypes();
      final order = await api.getOrder(_order.id);
      final appointments = await api.getAppointments(_order.id);
      final slots = await api.getTimeSlots(_order.vendorId);
      final quotes = await api.getQuotes(_order.id);
      final policies = await api.getPolicies(_order.id);
      final history = await api.getOrderHistory(_order.id);
      final payment = await api.getPayment(_order.id);
      final complaints = await api.getComplaints(_order.id);
      final stains = <int, List<Stain>>{};
      for (final item in order.items) {
        stains[item.id] = await api.getStains(item.id);
      }
      if (mounted) {
        setState(() {
          _order = order;
          _appointments = appointments;
          _slots = slots;
          _quotes = quotes;
          _stains = stains;
          _policies = policies;
          _history = history;
          _payment = payment;
          _complaints = complaints;
          _error = null;
        });
      }
    } catch (e) {
      if (mounted) setState(() => _error = 'Bilgiler yüklenemedi.');
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  Appointment? get _activeAppointment {
    for (final appointment in _appointments) {
      if (appointment.isActive && appointment.appointmentType == _bookingType) {
        return appointment;
      }
    }
    return null;
  }

  Quote? get _quote {
    for (final quote in _quotes) {
      if (quote.isSentFinal) return quote;
    }
    return null;
  }

  Quote? get _estimateQuote {
    for (final quote in _quotes) {
      if (quote.quoteType == 'estimate') return quote;
    }
    return null;
  }

  List<Appointment> get _pastAppointments =>
      _appointments.where((a) => !a.isActive).toList();

  String? get _bookingType => bookingTypeFor(_order.status);

  bool get _courierDone => _appointments.any(
    (a) => a.appointmentType == _order.handoffType && a.status == 'completed',
  );

  String _slotText(int slotId) {
    for (final slot in _slots) {
      if (slot.id == slotId) return '${slot.dayText}  ${slot.hourText}';
    }
    return 'Seçilen saat';
  }

  Future<void> _doAction(Future<void> Function() action, String message) async {
    setState(() {
      _busy = true;
      _error = null;
    });

    try {
      await action();
      _showMessage(message);
      _selectedSlotId = null;
      await _load();
    } on ApiException catch (e) {
      _showMessage(e.message);
    } catch (e) {
      _showMessage('Sunucuya bağlanılamadı.');
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  void _showMessage(String text) {
    if (!mounted) return;
    ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(text)));
  }

  Future<void> _payDemo(String outcome) async {
    final key = _paymentKey ??= newRequestKey();
    await _doAction(() async {
      await api.payDemo(_order.id, outcome, key);
      _paymentKey = null;
    }, outcome == 'succeeded' ? 'Ödeme alındı.' : 'Ödeme başarısız oldu.');
  }

  Future<void> _confirmCancel(Appointment appointment) async {
    final yes = await showDialog<bool>(
      context: context,
      builder: (dialogContext) => AlertDialog(
        title: const Text('Randevu iptal edilsin mi?'),
        content: Text(_slotText(appointment.timeSlotId)),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(dialogContext, false),
            child: const Text('Vazgeç'),
          ),
          FilledButton(
            onPressed: () => Navigator.pop(dialogContext, true),
            child: const Text('İptal Et'),
          ),
        ],
      ),
    );

    if (yes == true) {
      await _doAction(
        () => api.cancelAppointment(appointment.id),
        'Randevunuz iptal edildi.',
      );
    }
  }

  Future<void> _reschedule(Appointment appointment) async {
    final slots = _slots
        .where(
          (slot) =>
              slot.slotType == appointment.appointmentType &&
              slot.id != appointment.timeSlotId,
        )
        .toList();

    final slotId = await showModalBottomSheet<int>(
      context: context,
      builder: (sheetContext) => SafeArea(
        child: SingleChildScrollView(
          padding: const EdgeInsets.all(24),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              const Text('Yeni saat seçin', style: headingStyle),
              const SizedBox(height: 12),
              SlotPicker(
                slots: slots,
                selectedId: null,
                onSelected: (id) => Navigator.pop(sheetContext, id),
              ),
            ],
          ),
        ),
      ),
    );

    if (slotId != null) {
      await _doAction(
        () => api.rescheduleAppointment(appointment.id, slotId),
        'Yeni saat talebiniz firmaya iletildi.',
      );
    }
  }

  Future<void> _openDeliveryQr(OrderItem item) async {
    await Navigator.of(context)
        .push(MaterialPageRoute(builder: (_) => DeliveryQrScreen(item: item)));
    await _load();
  }

  Future<void> _confirmReceipt() async {
    final yes = await showDialog<bool>(
      context: context,
      builder: (dialogContext) => AlertDialog(
        title: const Text('Halılarınızı aldınız mı?'),
        content: Text(
          '${_order.itemCount} halının tamamını aldığınızı onaylayın.',
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(dialogContext, false),
            child: const Text('Vazgeç'),
          ),
          FilledButton(
            onPressed: () => Navigator.pop(dialogContext, true),
            child: const Text('Evet, aldım'),
          ),
        ],
      ),
    );

    if (yes == true) {
      await _doAction(
        () => api.confirmReceipt(_order.id),
        'Teslim onayınız kaydedildi.',
      );
    }
  }

  Future<void> _openReviewForm() async {
    final review = await Navigator.of(context).push<ReviewDraft>(
      MaterialPageRoute(builder: (_) => const ReviewFormScreen()),
    );
    if (review == null) return;
    await _doAction(() async {
      await api.addReview(_order.id, review);
      _reviewed = true;
      for (final photo in review.photos) {
        await api.uploadReviewPhoto(_order.id, photo);
      }
    }, 'Değerlendirmeniz için teşekkürler.');
  }

  Future<void> _openComplaintForm() async {
    final complaint = await Navigator.of(context).push<ComplaintDraft>(
      MaterialPageRoute(builder: (_) => const ComplaintFormScreen()),
    );
    if (complaint == null) return;
    await _doAction(
      () => api.addComplaint(_order.id, complaint),
      'Şikâyetiniz alındı.',
    );
  }

  Future<void> _confirmCancelOrder() async {
    final yes = await showDialog<bool>(
      context: context,
      builder: (dialogContext) => AlertDialog(
        title: const Text('Sipariş iptal edilsin mi?'),
        content: const Text(
          'Alım randevunuz da iptal edilir. Bu işlem geri alınamaz.',
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(dialogContext, false),
            child: const Text('Vazgeç'),
          ),
          FilledButton(
            onPressed: () => Navigator.pop(dialogContext, true),
            child: const Text('Siparişi İptal Et'),
          ),
        ],
      ),
    );

    if (yes == true) {
      await _doAction(
        () => api.cancelOrder(_order.id),
        'Siparişiniz iptal edildi.',
      );
    }
  }

  Future<void> _acceptQuote(Quote quote) async {
    final yes = await showDialog<bool>(
      context: context,
      builder: (dialogContext) => AlertDialog(
        title: const Text('Fiyatı onaylıyor musunuz?'),
        content: Text(
          'Toplam: ${formatPrice(quote.totalAmount)}\n'
          'Onaydan sonra ödeme adımına geçilir.',
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(dialogContext, false),
            child: const Text('Vazgeç'),
          ),
          FilledButton(
            onPressed: () => Navigator.pop(dialogContext, true),
            child: const Text('Onayla'),
          ),
        ],
      ),
    );

    if (yes == true) {
      await _doAction(
        () => api.decideQuote(quote.id, true),
        'Fiyat onaylandı.',
      );
    }
  }

  Future<void> _rejectQuote(Quote quote) async {
    var reason = '';
    final yes = await showDialog<bool>(
      context: context,
      builder: (dialogContext) => AlertDialog(
        title: const Text('Fiyatı reddet'),
        content: TextField(
          decoration: const InputDecoration(labelText: 'Neden? (isteğe bağlı)'),
          maxLines: 2,
          onChanged: (value) => reason = value,
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(dialogContext, false),
            child: const Text('Vazgeç'),
          ),
          FilledButton(
            onPressed: () => Navigator.pop(dialogContext, true),
            child: const Text('Reddet'),
          ),
        ],
      ),
    );

    if (yes == true) {
      final text = reason.trim();
      await _doAction(
        () => api.decideQuote(
          quote.id,
          false,
          reason: text.isEmpty ? null : text,
        ),
        'Fiyat reddedildi. Firma size dönüş yapacak.',
      );
    }
  }

  Future<void> _reorder() async {
    setState(() => _busy = true);
    try {
      final draft = await api.getReorderDraft(_order.id);
      final vendor = await api.getVendor(draft.vendorId);
      if (!mounted) return;
      if (draft.hasSkipped) {
        _showMessage(
          'Arşivdeki halılar ve artık sunulmayan hizmetler eklenmedi.',
        );
      }
      await Navigator.of(context).push(
        MaterialPageRoute(
          builder: (_) => OrderFormScreen(vendor: vendor, reorder: draft),
        ),
      );
    } on ApiException catch (e) {
      _showMessage(e.message);
    } catch (e) {
      _showMessage('Sunucuya bağlanılamadı.');
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _useCampaign(Quote quote) async {
    final choice = await showModalBottomSheet<CampaignChoice>(
      context: context,
      isScrollControlled: true,
      builder: (_) => CampaignSheet(vendorId: _order.vendorId),
    );
    if (choice == null || !mounted) return;

    setState(() => _busy = true);
    try {
      final preview = await api.previewCampaign(_order.id, choice);
      if (!mounted) return;
      final yes = await showDialog<bool>(
        context: context,
        builder: (dialogContext) => AlertDialog(
          title: const Text('Kampanyalı fiyat'),
          content: Text(
            'Normal fiyat: ${formatPrice(preview.baseAmount)}\n'
            'İndirim: -${formatPrice(preview.discountAmount)}\n'
            'Ödenecek: ${formatPrice(preview.totalAmount)}',
          ),
          actions: [
            TextButton(
              onPressed: () => Navigator.pop(dialogContext, false),
              child: const Text('Vazgeç'),
            ),
            FilledButton(
              onPressed: () => Navigator.pop(dialogContext, true),
              child: const Text('Bu fiyatla onayla'),
            ),
          ],
        ),
      );
      if (yes == true) {
        await _doAction(
          () => api.decideQuote(
            quote.id,
            true,
            campaign: preview.acceptJson(choice),
          ),
          'Fiyat kampanyayla onaylandı.',
        );
      }
    } on ApiException catch (e) {
      _showMessage(e.message);
    } catch (e) {
      _showMessage('Sunucuya bağlanılamadı.');
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    return FormPage(
      overline: 'Sipariş #${_order.id}',
      title: _order.statusText,
      subtitle: '${_order.itemCount} halı  •  ${_order.dateText}',
      onRefresh: _load,
      children: [
        if (OrderChain.appliesTo(_order.status)) ...[
          const SizedBox(height: 16),
          OrderChain(status: _order.status),
        ],
        if (_history.isNotEmpty) ...[
          const SizedBox(height: 8),
          _buildHistory(),
        ],
        if (_quote != null) ...[
          const SizedBox(height: 16),
          QuoteCard(
            quote: _quote!,
            canDecide: _order.status == 'awaiting_price_approval',
            busy: _busy,
            onAccept: () => _acceptQuote(_quote!),
            onReject: () => _rejectQuote(_quote!),
            onCampaign: () => _useCampaign(_quote!),
            onShowEvidence: () => Navigator.of(context).push(
              MaterialPageRoute(
                builder: (_) => QuoteEvidenceScreen(
                  quoteId: _quote!.id,
                  items: _order.items,
                ),
              ),
            ),
          ),
        ] else if (_estimateQuote != null) ...[
          const SizedBox(height: 16),
          QuoteCard(
            quote: _estimateQuote!,
            title: 'Ön Fiyat',
            canDecide: false,
            busy: _busy,
            onAccept: () {},
            onReject: () {},
          ),
        ],
        if (_payment != null) ...[
          const SizedBox(height: 16),
          _buildPayment(_payment!),
        ],
        if (!_loading && _order.status == 'awaiting_payment') ...[
          const SizedBox(height: 12),
          FilledButton.icon(
            onPressed: _busy ? null : () => _payDemo('succeeded'),
            icon: const Icon(Icons.credit_card),
            label: const Text('Öde (demo)'),
          ),
          const SizedBox(height: 8),
          OutlinedButton(
            onPressed: _busy ? null : () => _payDemo('failed'),
            child: const Text('Başarısız ödeme dene (demo)'),
          ),
          const SmallNote(
            'Sunum için kurgusal ödeme. Kartınızdan para çekilmez.',
          ),
        ],
        if (!_loading && _order.handoffType != null) ...[
          const SizedBox(height: 16),
          HandoffCard(
            order: _order,
            courierDone: _courierDone,
            busy: _busy,
            onShowQr: _openDeliveryQr,
            onConfirm: _confirmReceipt,
          ),
        ],
        SectionHeading(
          _bookingType == null
              ? 'Randevu'
              : '${appointmentTypeNames[_bookingType]} randevusu',
        ),
        const SizedBox(height: 8),
        if (_loading)
          const Padding(
            padding: EdgeInsets.all(24),
            child: Center(child: CircularProgressIndicator()),
          )
        else
          _buildAppointmentSection(),

        if (!_loading && _pastAppointments.isNotEmpty) ...[
          const SectionHeading('Önceki randevular'),
          const SizedBox(height: 8),
          for (final old in _pastAppointments)
            ListTile(
              contentPadding: const EdgeInsets.symmetric(horizontal: 6),
              leading: const Icon(Icons.history),
              title: Text(_slotText(old.timeSlotId)),
              subtitle: Text(
                '${old.typeText}  •  ${old.statusText}  •  ${old.sourceText}',
              ),
            ),
        ],
        if (!_loading) _buildCarpetsSection(),
        if (_policies != null && !_order.isFinished) ...[
          const SizedBox(height: 24),
          PolicyCard(
            policies: _policies!,
            busy: _busy,
            onAcceptTerms: () => _doAction(
              () => api.acceptTerms(_order.id, _policies!.termsVersion),
              'Hizmet koşulları kabul edildi.',
            ),
            onPhotoChanged: (allowed) => _doAction(
              () => api.setPhotoConsent(
                _order.id,
                _policies!.photoVersion,
                allowed,
              ),
              allowed ? 'Fotoğraf izni verildi.' : 'Fotoğraf izni kapatıldı.',
            ),
            onAiChanged: (allowed) => _doAction(
              () => api.setAiConsent(_order.id, _policies!.aiVersion, allowed),
              allowed
                  ? 'Yapay zekâ analizi izni verildi.'
                  : 'Yapay zekâ analizi izni kapatıldı.',
            ),
          ),
        ],
        if (!_loading && _order.status == 'delivered') ...[
          const SizedBox(height: 24),
          FilledButton.icon(
            onPressed: _busy ? null : _reorder,
            icon: const Icon(Icons.replay),
            label: const Text('Tekrar sipariş ver'),
          ),
        ],
        if (!_loading && _order.status == 'delivered' && !_reviewed) ...[
          const SizedBox(height: 24),
          OutlinedButton.icon(
            onPressed: _busy ? null : _openReviewForm,
            icon: const Icon(Icons.star_outline),
            label: const Text('Firmayı değerlendir'),
          ),
        ],
        if (!_loading) ...[
          const SizedBox(height: 24),
          _buildComplaintsSection(),
        ],
        if (!_loading && _order.isBeforePickup) ...[
          const SizedBox(height: 16),
          TextButton.icon(
            onPressed: _busy ? null : _confirmCancelOrder,
            icon: const Icon(Icons.close),
            label: const Text('Siparişi iptal et'),
            style: TextButton.styleFrom(foregroundColor: Colors.red),
          ),
        ],
        if (_error != null) ...[
          const SizedBox(height: 12),
          Text(_error!, style: const TextStyle(color: Colors.red)),
        ],
      ],
    );
  }

  Future<void> _openStainForm(OrderItem item) async {
    final stain = await Navigator.of(context).push<StainDraft>(
      MaterialPageRoute(builder: (_) => StainFormScreen(carpetName: item.name)),
    );
    if (stain == null) return;
    await _doAction(
      () => api.addStain(item.id, stain),
      'Leke bilgisi kaydedildi.',
    );
  }

  Future<void> _openEvidence(OrderItem item) async {
    await Navigator.of(context).push(
      MaterialPageRoute(
        builder: (_) => CarpetEvidenceScreen(
          item: item,
          canReport: _order.isBeforePickup,
          photoAllowed: _policies?.photoAllowed ?? false,
          aiAllowed: _policies?.aiAllowed ?? false,
        ),
      ),
    );
  }

  Widget _buildCarpetsSection() {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        const SectionHeading('Halılarınız'),
        const SizedBox(height: 8),
        for (final item in _order.items)
          Card(
            child: Padding(
              padding: const EdgeInsets.all(16),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    item.name,
                    style: const TextStyle(fontWeight: FontWeight.bold),
                  ),
                  const SizedBox(height: 4),
                  if ((_stains[item.id] ?? []).isEmpty)
                    const Text(
                      'Leke bildirilmedi.',
                      style: TextStyle(color: Colors.black54),
                    ),
                  for (final stain in _stains[item.id] ?? [])
                    Padding(
                      padding: const EdgeInsets.only(top: 4),
                      child: Text('${stain.typeName}  •  ${stain.detailText}'),
                    ),
                  if (item.stainTreatment)
                    const Padding(
                      padding: EdgeInsets.only(top: 4),
                      child: Text(
                        'Leke çıkarma işlemi istendi.',
                        style: TextStyle(color: AppColors.deep),
                      ),
                    ),
                  Wrap(
                    children: [
                      if (item.trackingCode != null)
                        TextButton.icon(
                          onPressed: () => showTrackingQr(context, item),
                          icon: const Icon(Icons.qr_code_2),
                          label: const Text('Takip kodu'),
                        ),
                      TextButton.icon(
                        onPressed: () => _openEvidence(item),
                        icon: const Icon(Icons.photo_library_outlined),
                        label: const Text('Fotoğraf ve hasar'),
                      ),
                      if (_order.isBeforePickup)
                        TextButton.icon(
                          onPressed: _busy ? null : () => _openStainForm(item),
                          icon: const Icon(Icons.add),
                          label: const Text('Leke bildir'),
                        ),
                    ],
                  ),
                ],
              ),
            ),
          ),
      ],
    );
  }

  Widget _buildPayment(Payment payment) {
    return Card(
      child: ListTile(
        leading: Icon(
          payment.isPaid ? Icons.check_circle : Icons.payments_outlined,
          color: AppColors.icon,
        ),
        title: Text(payment.statusText),
        subtitle: Text(payment.detailText),
      ),
    );
  }

  // timeline, newest first
  Widget _buildHistory() {
    final shown = _showAllHistory ? _history : _history.take(4).toList();
    return SoftBox(
      child: Padding(
        padding: const EdgeInsets.symmetric(vertical: 12),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            for (var i = 0; i < shown.length; i++)
              _buildStep(
                shown[i],
                isNow: i == 0,
                isLast: i == shown.length - 1,
              ),
            if (_history.length > 4)
              TextButton(
                onPressed: () =>
                    setState(() => _showAllHistory = !_showAllHistory),
                child: Text(
                  _showAllHistory ? 'Daha az göster' : 'Tümünü göster',
                ),
              ),
          ],
        ),
      ),
    );
  }

  Widget _buildStep(
    StatusChange change, {
    required bool isNow,
    required bool isLast,
  }) {
    return IntrinsicHeight(
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Column(
            children: [
              Container(
                margin: const EdgeInsets.only(top: 4),
                width: 11,
                height: 11,
                decoration: BoxDecoration(
                  shape: BoxShape.circle,
                  color: isNow
                      ? AppColors.deep
                      : AppColors.deep.withValues(alpha: 0.35),
                ),
              ),
              if (!isLast)
                Expanded(
                  child: Container(
                    width: 2,
                    color: AppColors.deep.withValues(alpha: 0.2),
                  ),
                ),
            ],
          ),
          const SizedBox(width: 12),
          Expanded(
            child: Padding(
              padding: EdgeInsets.only(bottom: isLast ? 0 : 14),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    orderStatusNames[change.status] ?? change.status,
                    style: TextStyle(
                      fontWeight: isNow ? FontWeight.bold : FontWeight.normal,
                    ),
                  ),
                  Text(
                    change.dateText,
                    style: const TextStyle(fontSize: 12, color: Colors.black54),
                  ),
                ],
              ),
            ),
          ),
        ],
      ),
    );
  }

  Widget _buildComplaintsSection() {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        for (final complaint in _complaints)
          Card(
            child: ListTile(
              leading: const Icon(
                Icons.support_agent_outlined,
                color: AppColors.icon,
              ),
              title: Text(
                '${complaint.categoryText}  •  ${complaint.statusText}',
              ),
              subtitle: Text(
                [
                  complaint.description,
                  if (complaint.resolution != null)
                    'Yanıt: ${complaint.resolution}',
                ].join('\n'),
              ),
            ),
          ),
        Align(
          alignment: Alignment.centerRight,
          child: TextButton.icon(
            onPressed: _busy ? null : _openComplaintForm,
            icon: const Icon(Icons.support_agent_outlined),
            label: const Text('Şikâyet oluştur'),
          ),
        ),
      ],
    );
  }

  Widget _buildAppointmentSection() {
    final type = _bookingType;
    if (type == null) {
      return const Text('Bu aşamada randevu gerekmiyor.');
    }

    final appointment = _activeAppointment;

    if (appointment == null) {
      return Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          const Text('Henüz onaylı bir randevu yok. Bir saat seçin:'),
          const SizedBox(height: 12),
          SlotPicker(
            slots: _slots.where((slot) => slot.slotType == type).toList(),
            selectedId: _selectedSlotId,
            onSelected: (id) => setState(() => _selectedSlotId = id),
          ),
          const SizedBox(height: 16),
          FilledButton(
            onPressed: _busy || _selectedSlotId == null
                ? null
                : () => _doAction(
                    () =>
                        api.bookAppointment(_order.id, _selectedSlotId!, type),
                    'Saat talebiniz firmaya iletildi.',
                  ),
            child: const Text('Randevu Talep Et'),
          ),
        ],
      );
    }

    if (appointment.isVendorProposal) {
      return Card(
        child: Padding(
          padding: const EdgeInsets.all(16),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              const Text('Firma yeni bir saat önerdi', style: headingStyle),
              const SizedBox(height: 4),
              Text(_slotText(appointment.timeSlotId)),
              const SizedBox(height: 16),
              Row(
                children: [
                  Expanded(
                    child: OutlinedButton(
                      onPressed: _busy
                          ? null
                          : () => _doAction(
                              () =>
                                  api.answerAppointment(appointment.id, false),
                              'Öneriyi reddettiniz.',
                            ),
                      child: const Text('Reddet'),
                    ),
                  ),
                  const SizedBox(width: 12),
                  Expanded(
                    child: FilledButton(
                      onPressed: _busy
                          ? null
                          : () => _doAction(
                              () => api.answerAppointment(appointment.id, true),
                              'Randevu onaylandı.',
                            ),
                      child: const Text('Onayla'),
                    ),
                  ),
                ],
              ),
            ],
          ),
        ),
      );
    }

    final confirmed = appointment.status == 'confirmed';
    return Card(
      child: Column(
        children: [
          ListTile(
            leading: Icon(
              confirmed ? Icons.check_circle : Icons.hourglass_top,
              color: AppColors.icon,
            ),
            title: Text(
              confirmed ? 'Randevunuz onaylandı' : 'Firma onayı bekleniyor',
            ),
            subtitle: Text(_slotText(appointment.timeSlotId)),
          ),
          Padding(
            padding: const EdgeInsets.only(right: 8, bottom: 8),
            child: Align(
              alignment: Alignment.centerRight,
              child: Wrap(
                alignment: WrapAlignment.end,
                children: [
                  TextButton.icon(
                    onPressed: _busy ? null : () => _reschedule(appointment),
                    icon: const Icon(Icons.schedule),
                    label: const Text('Saati değiştir'),
                  ),
                  TextButton.icon(
                    onPressed: _busy ? null : () => _confirmCancel(appointment),
                    icon: const Icon(Icons.close),
                    label: const Text('Randevuyu iptal et'),
                    style: TextButton.styleFrom(foregroundColor: Colors.red),
                  ),
                ],
              ),
            ),
          ),
        ],
      ),
    );
  }
}
