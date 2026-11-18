import 'package:flutter/material.dart';
import 'veriler.dart';

class Siparisler extends StatefulWidget {
  const Siparisler({super.key});

  @override
  State<Siparisler> createState() => _SiparislerState();
}

class _SiparislerState extends State<Siparisler> {
  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: const Text('Siparişler'),
      ),
      body: Padding(
        padding: const EdgeInsets.all(30),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            const Text(
              'Sipariş Yönetimi',
              style: TextStyle(
                fontSize: 30,
                fontWeight: FontWeight.bold,
              ),
            ),
            const SizedBox(height: 25),

            ElevatedButton.icon(
              onPressed: () {
                _yeniSiparisEkle();
              },
              icon: const Icon(Icons.add),
              label: const Text('Yeni Sipariş Ekle'),
            ),

            const SizedBox(height: 30),

            Expanded(
              child: siparisler.isEmpty
                  ? Card(
                      child: Center(
                        child: Text(
                          'Henüz sipariş bulunmuyor.',
                          style: TextStyle(
                            fontSize: 18,
                            color: Colors.grey.shade600,
                          ),
                        ),
                      ),
                    )
                  : ListView.builder(
                      itemCount: siparisler.length,
                      itemBuilder: (context, index) {
                        final siparis = siparisler[index];

                        return Card(
                          margin: const EdgeInsets.only(bottom: 15),
                          elevation: 3,
                          shape: RoundedRectangleBorder(
                            borderRadius: BorderRadius.circular(12),
                          ),
                          child: ListTile(
                            leading: CircleAvatar(
                              child: Icon(
                                siparis['durum'] == 'Teslim Edildi'
                                    ? Icons.check
                                    : siparis['durum'] == 'Hazır'
                                        ? Icons.inventory_2
                                        : siparis['durum'] == 'Yıkamada'
                                            ? Icons.local_laundry_service
                                            : Icons.access_time,
                              ),
                            ),

                            title: Text(
                              siparis['musteri'] ?? '',
                              style: const TextStyle(
                                fontSize: 18,
                                fontWeight: FontWeight.bold,
                              ),
                            ),

                            subtitle: Padding(
                              padding: const EdgeInsets.only(top: 8),
                              child: Column(
                                crossAxisAlignment: CrossAxisAlignment.start,
                                children: [
                                  Text(
                                    '📞 Telefon: ${siparis['telefon'] ?? ''}',
                                  ),
                                  Text(
                                    '🧺 Halı Adedi: ${siparis['haliAdedi'] ?? ''}',
                                  ),
                                  Text(
                                    '📐 Metrekare: ${siparis['metrekare'] ?? ''} m²',
                                  ),
                                  Text(
                                    '💰 m² Fiyatı: ${siparis['m2Fiyati'] ?? ''} ₺',
                                  ),
                                  Text(
                                    '💵 Toplam Tutar: ${siparis['fiyat'] ?? ''} ₺',
                                  ),

                                  const SizedBox(height: 6),

                                  Wrap(
                                    spacing: 8,
                                    children: [
                                      Chip(
                                        label: Text(
                                          siparis['durum'] ?? 'Bekleyen',
                                        ),
                                      ),
                                      Chip(
                                        avatar: Icon(
                                          siparis['odemeDurumu'] == 'Ödendi'
                                              ? Icons.check_circle
                                              : Icons.pending,
                                          size: 18,
                                        ),
                                        label: Text(
                                          siparis['odemeDurumu'] ?? 'Ödenmedi',
                                        ),
                                      ),
                                    ],
                                  ),

                                  Text(
                                    'Alış Tarihi: ${siparis['alisTarihi'] ?? ''}',
                                  ),
                                  Text(
                                    'Teslim Tarihi: ${siparis['teslimTarihi'] ?? ''}',
                                  ),

                                  if ((siparis['not'] ?? '')
                                      .toString()
                                      .isNotEmpty)
                                    Text(
                                      'Not: ${siparis['not']}',
                                    ),
                                ],
                              ),
                            ),

                            trailing: Row(
                              mainAxisSize: MainAxisSize.min,
                              children: [
                                IconButton(
                                  tooltip: 'Düzenle',
                                  icon: const Icon(
                                    Icons.edit_outlined,
                                    size: 22,
                                  ),
                                  onPressed: () {
                                    _siparisDuzenle(context, index);
                                  },
                                ),
                                IconButton(
                                  tooltip: 'Sil',
                                  icon: const Icon(Icons.delete_outline),
                                  onPressed: () {
                                    _siparisSil(index);
                                  },
                                ),
                              ],
                            ),
                          ),
                        );
                      },
                    ),
            ),
          ],
        ),
      ),
    );
  }

  // =========================================================
  // YENİ SİPARİŞ EKLE
  // =========================================================

  void _yeniSiparisEkle() {
    final musteriController = TextEditingController();
    final telefonController = TextEditingController();
    final haliAdediController = TextEditingController();
    final metrekareController = TextEditingController();
    final fiyatController = TextEditingController();
    final notController = TextEditingController();

    String durum = 'Bekleyen';
    String odemeDurumu = 'Ödenmedi';

    DateTime? alisTarihi;
    DateTime? teslimTarihi;

    showDialog(
      context: context,
      builder: (dialogContext) {
        return StatefulBuilder(
          builder: (context, setDialogState) {
            return AlertDialog(
              title: const Text('Yeni Sipariş Ekle'),

              content: SizedBox(
                width: 400,
                child: SingleChildScrollView(
                  child: Column(
                    mainAxisSize: MainAxisSize.min,
                    children: [
                      TextField(
                        controller: musteriController,
                        decoration: const InputDecoration(
                          labelText: 'Müşteri Adı Soyadı',
                          prefixIcon: Icon(Icons.person),
                        ),
                      ),

                      const SizedBox(height: 10),

                      TextField(
                        controller: telefonController,
                        decoration: const InputDecoration(
                          labelText: 'Telefon',
                          prefixIcon: Icon(Icons.phone),
                        ),
                      ),

                      const SizedBox(height: 10),

                      TextField(
                        controller: haliAdediController,
                        keyboardType: TextInputType.number,
                        decoration: const InputDecoration(
                          labelText: 'Halı Adedi',
                          prefixIcon: Icon(Icons.numbers),
                        ),
                      ),

                      const SizedBox(height: 10),

                      TextField(
                        controller: metrekareController,
                        keyboardType: TextInputType.number,
                        decoration: const InputDecoration(
                          labelText: 'Toplam Metrekare',
                          prefixIcon: Icon(Icons.square_foot),
                        ),
                      ),

                      const SizedBox(height: 10),

                      TextField(
                        controller: fiyatController,
                        keyboardType: TextInputType.number,
                        decoration: const InputDecoration(
                          labelText: 'm² Fiyatı (₺)',
                          prefixIcon: Icon(Icons.payments),
                        ),
                      ),

                      const SizedBox(height: 10),

                      DropdownButtonFormField<String>(
                        initialValue: durum,
                        decoration: const InputDecoration(
                          labelText: 'Sipariş Durumu',
                          prefixIcon: Icon(Icons.info_outline),
                        ),
                        items: const [
                          DropdownMenuItem(
                            value: 'Bekleyen',
                            child: Text('Bekleyen'),
                          ),
                          DropdownMenuItem(
                            value: 'Yıkamada',
                            child: Text('Yıkamada'),
                          ),
                          DropdownMenuItem(
                            value: 'Hazır',
                            child: Text('Hazır'),
                          ),
                          DropdownMenuItem(
                            value: 'Teslim Edildi',
                            child: Text('Teslim Edildi'),
                          ),
                        ],
                        onChanged: (value) {
                          if (value != null) {
                            setDialogState(() {
                              durum = value;
                            });
                          }
                        },
                      ),

                      const SizedBox(height: 10),

                      DropdownButtonFormField<String>(
                        initialValue: odemeDurumu,
                        decoration: const InputDecoration(
                          labelText: 'Ödeme Durumu',
                          prefixIcon: Icon(Icons.payment),
                        ),
                        items: const [
                          DropdownMenuItem(
                            value: 'Ödenmedi',
                            child: Text('Ödenmedi'),
                          ),
                          DropdownMenuItem(
                            value: 'Ödendi',
                            child: Text('Ödendi'),
                          ),
                        ],
                        onChanged: (value) {
                          if (value != null) {
                            setDialogState(() {
                              odemeDurumu = value;
                            });
                          }
                        },
                      ),

                      const SizedBox(height: 10),

                      ListTile(
                        contentPadding: EdgeInsets.zero,
                        leading: const Icon(Icons.calendar_today),
                        title: Text(
                          alisTarihi == null
                              ? 'Alış Tarihi Seç'
                              : 'Alış Tarihi: ${_tarihYaz(alisTarihi!)}',
                        ),
                        onTap: () async {
                          final secilenTarih = await showDatePicker(
                            context: context,
                            initialDate: alisTarihi ?? DateTime.now(),
                            firstDate: DateTime(2024),
                            lastDate: DateTime(2035),
                          );

                          if (secilenTarih != null) {
                            setDialogState(() {
                              alisTarihi = secilenTarih;

                              if (teslimTarihi != null &&
                                  teslimTarihi!.isBefore(alisTarihi!)) {
                                teslimTarihi = null;
                              }
                            });
                          }
                        },
                      ),

                      const SizedBox(height: 10),

                      ListTile(
                        contentPadding: EdgeInsets.zero,
                        leading: const Icon(Icons.event_available),
                        title: Text(
                          teslimTarihi == null
                              ? 'Teslim Tarihi Seç'
                              : 'Teslim Tarihi: ${_tarihYaz(teslimTarihi!)}',
                        ),
                        onTap: () async {
                          final secilenTarih = await showDatePicker(
                            context: context,
                            initialDate: teslimTarihi ??
                                alisTarihi ??
                                DateTime.now(),
                            firstDate: alisTarihi ?? DateTime(2024),
                            lastDate: DateTime(2035),
                          );

                          if (secilenTarih != null) {
                            setDialogState(() {
                              teslimTarihi = secilenTarih;
                            });
                          }
                        },
                      ),

                      const SizedBox(height: 10),

                      TextField(
                        controller: notController,
                        maxLines: 3,
                        decoration: const InputDecoration(
                          labelText: 'Not',
                          prefixIcon: Icon(Icons.note),
                        ),
                      ),
                    ],
                  ),
                ),
              ),

              actions: [
                TextButton(
                  onPressed: () {
                    Navigator.pop(dialogContext);
                  },
                  child: const Text('İptal'),
                ),

                ElevatedButton(
                  onPressed: () {
                    if (musteriController.text.trim().isEmpty) {
                      return;
                    }

                    final metrekare = double.tryParse(
                          metrekareController.text.replaceAll(',', '.'),
                        ) ??
                        0;

                    final m2Fiyati = double.tryParse(
                          fiyatController.text.replaceAll(',', '.'),
                        ) ??
                        0;

                    final toplamTutar = metrekare * m2Fiyati;

                    setState(() {
                      siparisler.add({
                        'musteri': musteriController.text,
                        'telefon': telefonController.text,
                        'haliAdedi': haliAdediController.text,
                        'metrekare': metrekareController.text,
                        'fiyat': toplamTutar.toStringAsFixed(2),
                        'm2Fiyati': fiyatController.text,
                        'durum': durum,
                        'odemeDurumu': odemeDurumu,
                        'alisTarihi':
                            alisTarihi == null ? '' : _tarihYaz(alisTarihi!),
                        'teslimTarihi': teslimTarihi == null
                            ? ''
                            : _tarihYaz(teslimTarihi!),
                        'not': notController.text,
                      });
                    });

                    Navigator.pop(dialogContext);
                  },
                  child: const Text('Siparişi Kaydet'),
                ),
              ],
            );
          },
        );
      },
    );
  }

  // =========================================================
  // SİPARİŞ DÜZENLE
  // =========================================================

  void _siparisDuzenle(BuildContext context, int index) {
    final siparis = siparisler[index];

    final musteriController =
        TextEditingController(text: siparis['musteri'] ?? '');

    final telefonController =
        TextEditingController(text: siparis['telefon'] ?? '');

    final haliAdediController =
        TextEditingController(text: siparis['haliAdedi'] ?? '');

    final metrekareController =
        TextEditingController(text: siparis['metrekare'] ?? '');

    final fiyatController =
        TextEditingController(text: siparis['m2Fiyati'] ?? '');

    final notController =
        TextEditingController(text: siparis['not'] ?? '');

    String durum = siparis['durum'] ?? 'Bekleyen';
    String odemeDurumu = siparis['odemeDurumu'] ?? 'Ödenmedi';

    DateTime? alisTarihi = _tarihOku(siparis['alisTarihi']);
    DateTime? teslimTarihi = _tarihOku(siparis['teslimTarihi']);

    showDialog(
      context: context,
      builder: (dialogContext) {
        return StatefulBuilder(
          builder: (context, setDialogState) {
            return AlertDialog(
              title: const Text('Siparişi Düzenle'),

              content: SizedBox(
                width: 400,
                child: SingleChildScrollView(
                  child: Column(
                    mainAxisSize: MainAxisSize.min,
                    children: [
                      TextField(
                        controller: musteriController,
                        decoration: const InputDecoration(
                          labelText: 'Müşteri Adı Soyadı',
                          prefixIcon: Icon(Icons.person),
                        ),
                      ),

                      const SizedBox(height: 10),

                      TextField(
                        controller: telefonController,
                        decoration: const InputDecoration(
                          labelText: 'Telefon',
                          prefixIcon: Icon(Icons.phone),
                        ),
                      ),

                      const SizedBox(height: 10),

                      TextField(
                        controller: haliAdediController,
                        keyboardType: TextInputType.number,
                        decoration: const InputDecoration(
                          labelText: 'Halı Adedi',
                          prefixIcon: Icon(Icons.numbers),
                        ),
                      ),

                      const SizedBox(height: 10),

                      TextField(
                        controller: metrekareController,
                        keyboardType: TextInputType.number,
                        decoration: const InputDecoration(
                          labelText: 'Toplam Metrekare',
                          prefixIcon: Icon(Icons.square_foot),
                        ),
                      ),

                      const SizedBox(height: 10),

                      TextField(
                        controller: fiyatController,
                        keyboardType: TextInputType.number,
                        decoration: const InputDecoration(
                          labelText: 'm² Fiyatı (₺)',
                          prefixIcon: Icon(Icons.payments),
                        ),
                      ),

                      const SizedBox(height: 10),

                      DropdownButtonFormField<String>(
                        initialValue: durum,
                        decoration: const InputDecoration(
                          labelText: 'Sipariş Durumu',
                          prefixIcon: Icon(Icons.info_outline),
                        ),
                        items: const [
                          DropdownMenuItem(
                            value: 'Bekleyen',
                            child: Text('Bekleyen'),
                          ),
                          DropdownMenuItem(
                            value: 'Yıkamada',
                            child: Text('Yıkamada'),
                          ),
                          DropdownMenuItem(
                            value: 'Hazır',
                            child: Text('Hazır'),
                          ),
                          DropdownMenuItem(
                            value: 'Teslim Edildi',
                            child: Text('Teslim Edildi'),
                          ),
                        ],
                        onChanged: (value) {
                          if (value != null) {
                            setDialogState(() {
                              durum = value;
                            });
                          }
                        },
                      ),

                      const SizedBox(height: 10),

                      DropdownButtonFormField<String>(
                        initialValue: odemeDurumu,
                        decoration: const InputDecoration(
                          labelText: 'Ödeme Durumu',
                          prefixIcon: Icon(Icons.payment),
                        ),
                        items: const [
                          DropdownMenuItem(
                            value: 'Ödenmedi',
                            child: Text('Ödenmedi'),
                          ),
                          DropdownMenuItem(
                            value: 'Ödendi',
                            child: Text('Ödendi'),
                          ),
                        ],
                        onChanged: (value) {
                          if (value != null) {
                            setDialogState(() {
                              odemeDurumu = value;
                            });
                          }
                        },
                      ),

                      const SizedBox(height: 10),

                      ListTile(
                        contentPadding: EdgeInsets.zero,
                        leading: const Icon(Icons.calendar_today),
                        title: Text(
                          alisTarihi == null
                              ? 'Alış Tarihi Seç'
                              : 'Alış Tarihi: ${_tarihYaz(alisTarihi!)}',
                        ),
                        onTap: () async {
                          final secilenTarih = await showDatePicker(
                            context: context,
                            initialDate: alisTarihi ?? DateTime.now(),
                            firstDate: DateTime(2024),
                            lastDate: DateTime(2035),
                          );

                          if (secilenTarih != null) {
                            setDialogState(() {
                              alisTarihi = secilenTarih;

                              if (teslimTarihi != null &&
                                  teslimTarihi!.isBefore(alisTarihi!)) {
                                teslimTarihi = null;
                              }
                            });
                          }
                        },
                      ),

                      const SizedBox(height: 10),

                      ListTile(
                        contentPadding: EdgeInsets.zero,
                        leading: const Icon(Icons.event_available),
                        title: Text(
                          teslimTarihi == null
                              ? 'Teslim Tarihi Seç'
                              : 'Teslim Tarihi: ${_tarihYaz(teslimTarihi!)}',
                        ),
                        onTap: () async {
                          final secilenTarih = await showDatePicker(
                            context: context,
                            initialDate: teslimTarihi ??
                                alisTarihi ??
                                DateTime.now(),
                            firstDate: alisTarihi ?? DateTime(2024),
                            lastDate: DateTime(2035),
                          );

                          if (secilenTarih != null) {
                            setDialogState(() {
                              teslimTarihi = secilenTarih;
                            });
                          }
                        },
                      ),

                      const SizedBox(height: 10),

                      TextField(
                        controller: notController,
                        maxLines: 3,
                        decoration: const InputDecoration(
                          labelText: 'Not',
                          prefixIcon: Icon(Icons.note),
                        ),
                      ),
                    ],
                  ),
                ),
              ),

              actions: [
                TextButton(
                  onPressed: () {
                    Navigator.pop(dialogContext);
                  },
                  child: const Text('İptal'),
                ),

                ElevatedButton(
                  onPressed: () {
                    final metrekare = double.tryParse(
                          metrekareController.text.replaceAll(',', '.'),
                        ) ??
                        0;

                    final m2Fiyati = double.tryParse(
                          fiyatController.text.replaceAll(',', '.'),
                        ) ??
                        0;

                    final toplamTutar = metrekare * m2Fiyati;

                    setState(() {
                      siparisler[index] = {
                        'musteri': musteriController.text,
                        'telefon': telefonController.text,
                        'haliAdedi': haliAdediController.text,
                        'metrekare': metrekareController.text,
                        'fiyat': toplamTutar.toStringAsFixed(2),
                        'm2Fiyati': fiyatController.text,
                        'durum': durum,
                        'odemeDurumu': odemeDurumu,
                        'alisTarihi':
                            alisTarihi == null ? '' : _tarihYaz(alisTarihi!),
                        'teslimTarihi': teslimTarihi == null
                            ? ''
                            : _tarihYaz(teslimTarihi!),
                        'not': notController.text,
                      };
                    });

                    Navigator.pop(dialogContext);
                  },
                  child: const Text('Değişiklikleri Kaydet'),
                ),
              ],
            );
          },
        );
      },
    );
  }

  // =========================================================
  // SİPARİŞ SİL
  // =========================================================

  void _siparisSil(int index) {
    showDialog(
      context: context,
      builder: (dialogContext) {
        return AlertDialog(
          title: const Text('Siparişi Sil'),
          content: const Text(
            'Bu siparişi silmek istediğinize emin misiniz?',
          ),
          actions: [
            TextButton(
              onPressed: () {
                Navigator.pop(dialogContext);
              },
              child: const Text('İptal'),
            ),
            ElevatedButton(
              onPressed: () {
                setState(() {
                  siparisler.removeAt(index);
                });

                Navigator.pop(dialogContext);
              },
              child: const Text('Sil'),
            ),
          ],
        );
      },
    );
  }

  // =========================================================
  // TARİH YARDIMCI FONKSİYONLARI
  // =========================================================

  String _tarihYaz(DateTime tarih) {
    return '${tarih.day}/${tarih.month}/${tarih.year}';
  }

  DateTime? _tarihOku(dynamic tarih) {
    if (tarih == null || tarih.toString().trim().isEmpty) {
      return null;
    }

    try {
      final parcalar = tarih.toString().split('/');

      if (parcalar.length != 3) {
        return null;
      }

      return DateTime(
        int.parse(parcalar[2]),
        int.parse(parcalar[1]),
        int.parse(parcalar[0]),
      );
    } catch (_) {
      return null;
    }
  }
}
