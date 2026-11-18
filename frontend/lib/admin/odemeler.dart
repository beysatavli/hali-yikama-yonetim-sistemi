import 'package:flutter/material.dart';
import 'veriler.dart';

class Odemeler extends StatefulWidget {
  const Odemeler({super.key});

  @override
  State<Odemeler> createState() => _OdemelerState();
}

class _OdemelerState extends State<Odemeler> {
  double get toplamTahsilat {
  double toplam = 0;

  for (var siparis in siparisler) {
    if (siparis['odemeDurumu'] == 'Ödendi') {
      toplam += double.tryParse(
            siparis['fiyat']?.toString() ?? '0',
          ) ??
          0;
    }
  }

  return toplam;
}
int get odenenSayisi {
  return siparisler
      .where((siparis) => siparis['odemeDurumu'] == 'Ödendi')
      .length;
}

int get odenmemisSayisi {
  return siparisler
      .where((siparis) => siparis['odemeDurumu'] != 'Ödendi')
      .length;
}
  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: const Text('Ödemeler'),
      ),
      body: Padding(
        padding: const EdgeInsets.all(20),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            const Text(
              'Ödeme Yönetimi',
              style: TextStyle(
                fontSize: 30,
                fontWeight: FontWeight.bold,
              ),
            ),
            const SizedBox(height: 25),
            Row(
  children: [
    Expanded(
      child: Card(
        child: Padding(
          padding: const EdgeInsets.all(20),
          child: Column(
            children: [
              const Icon(Icons.account_balance_wallet, size: 30),
              const SizedBox(height: 10),
              const Text('Toplam Tahsilat'),
              const SizedBox(height: 5),
              Text(
                '${toplamTahsilat.toStringAsFixed(2)} ₺',
                style: const TextStyle(
                  fontSize: 22,
                  fontWeight: FontWeight.bold,
                ),
              ),
            ],
          ),
        ),
      ),
    ),
    const SizedBox(width: 15),
    Expanded(
      child: Card(
        child: Padding(
          padding: const EdgeInsets.all(20),
          child: Column(
            children: [
              const Icon(Icons.check_circle, size: 30),
              const SizedBox(height: 10),
              const Text('Ödenen Sipariş'),
              const SizedBox(height: 5),
              Text(
                odenenSayisi.toString(),
                style: const TextStyle(
                  fontSize: 22,
                  fontWeight: FontWeight.bold,
                ),
              ),
            ],
          ),
        ),
      ),
    ),
    const SizedBox(width: 15),
    Expanded(
      child: Card(
        child: Padding(
          padding: const EdgeInsets.all(20),
          child: Column(
            children: [
              const Icon(Icons.pending, size: 30),
              const SizedBox(height: 10),
              const Text('Ödenmemiş Sipariş'),
              const SizedBox(height: 5),
              Text(
                odenmemisSayisi.toString(),
                style: const TextStyle(
                  fontSize: 22,
                  fontWeight: FontWeight.bold,
                ),
              ),
            ],
          ),
        ),
      ),
    ),
  ],
),

const SizedBox(height: 25),

            Expanded(
              child: siparisler.isEmpty
                  ? const Center(
                      child: Text(
                        'Henüz ödeme kaydı bulunmuyor.',
                        style: TextStyle(fontSize: 18),
                      ),
                    )
                  : ListView.builder(
                      itemCount: siparisler.length,
                      itemBuilder: (context, index) {
                        final siparis = siparisler[index];

                        final odendi =
                            siparis['odemeDurumu'] == 'Ödendi';

                        return Card(
                          margin: const EdgeInsets.only(bottom: 15),
                          child: ListTile(
                            leading: Icon(
                              odendi
                                  ? Icons.check_circle
                                  : Icons.pending,
                              size: 32,
                            ),
                            title: Text(
                              siparis['musteri'] ?? 'Müşteri',
                              style: const TextStyle(
                                fontWeight: FontWeight.bold,
                              ),
                            ),
                            subtitle: Text(
                              'Tutar: ${siparis['fiyat'] ?? '0'} ₺\n'
                              'Ödeme Durumu: ${siparis['odemeDurumu'] ?? 'Ödenmedi'}',
                            ),
                            trailing: ElevatedButton(
                              onPressed: () {
                                setState(() {
                                  siparis['odemeDurumu'] =
                                      odendi ? 'Ödenmedi' : 'Ödendi';
                                });
                              },
                              child: Text(
                                odendi ? 'Ödenmedi Yap' : 'Ödendi Yap',
                              ),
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
}