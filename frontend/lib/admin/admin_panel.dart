import 'package:flutter/material.dart';
import 'musteriler.dart';
import 'siparisler.dart';
import 'odemeler.dart';
import 'veriler.dart';

class AdminPanel extends StatefulWidget {
  const AdminPanel({super.key});

  @override
  State<AdminPanel> createState() => _AdminPanelState();
}

class _AdminPanelState extends State<AdminPanel> {

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: const Text('Halı Yıkama Yönetim Sistemi'),
      ),
      body: Row(
        children: [
          // SOL MENÜ
          Container(
            width: 220,
            color: Colors.blueGrey.shade900,
            child: Column(
              children: [
                const SizedBox(height: 30),

                const Text(
                  'ADMIN PANELİ',
                  style: TextStyle(
                    color: Colors.white,
                    fontSize: 22,
                    fontWeight: FontWeight.bold,
                  ),
                ),

                const SizedBox(height: 30),

                const ListTile(
                  leading: Icon(Icons.home, color: Colors.white),
                  title: Text(
                    'Ana Sayfa',
                    style: TextStyle(color: Colors.white),
                  ),
                ),

                ListTile(
                  leading: const Icon(Icons.people, color: Colors.white),
                  title: const Text(
                    'Müşteriler',
                    style: TextStyle(color: Colors.white),
                  ),
                  onTap: () {
                    Navigator.push(
                      context,
                      MaterialPageRoute(
                        builder: (context) => const Musteriler(),
                      ),
                    );
                  },
                ),

                ListTile(
                  leading:
                      const Icon(Icons.shopping_cart, color: Colors.white),
                  title: const Text(
                    'Siparişler',
                    style: TextStyle(color: Colors.white),
                  ),
                  onTap: () {
                    Navigator.push(
  context,
  MaterialPageRoute(
    builder: (context) => const Siparisler(),
  ),
).then((_) {
  setState(() {});
});
                  },
                ),

                ListTile(
                  leading: const Icon(Icons.payment, color: Colors.white),
                  title: const Text(
                    'Ödemeler',
                    style: TextStyle(color: Colors.white),
                  ),
                  onTap: () {
                    Navigator.push(
                      context,
                      MaterialPageRoute(
                        builder: (context) => const Odemeler(),
                      ),
                    );
                  },
                ),

                ListTile(
                  leading: const Icon(Icons.logout, color: Colors.white),
                  title: const Text(
                    'Çıkış',
                    style: TextStyle(color: Colors.white),
                  ),
                  onTap: () {
                    Navigator.popUntil(
                      context,
                      (route) => route.isFirst,
                    );
                  },
                ),
              ],
            ),
          ),

          // SAĞ TARAF - GENEL BAKIŞ
          Expanded(
            child: Padding(
              padding: const EdgeInsets.all(30),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  const Text(
                    'Genel Bakış',
                    style: TextStyle(
                      fontSize: 30,
                      fontWeight: FontWeight.bold,
                    ),
                  ),

                  const SizedBox(height: 30),

                  Wrap(
                    spacing: 20,
                    runSpacing: 20,
                    children: [
                      bilgiKarti(
                        'Toplam Sipariş',
                        siparisler.length.toString(),
                        Icons.shopping_cart,
                      ),
                      bilgiKarti(
                        'Bekleyen Sipariş',
                        siparisler
                            .where(
                              (siparis) =>
                                  siparis['durum'] == 'Bekleyen',
                            )
                            .length
                            .toString(),
                        Icons.access_time,
                      ),
                      bilgiKarti(
  'Yıkamada',
  siparisler
      .where(
        (siparis) =>
            siparis['durum'] == 'Yıkamada',
      )
      .length
      .toString(),
  Icons.local_laundry_service,
),
bilgiKarti(
  'Hazır',
  siparisler
      .where(
        (siparis) =>
            siparis['durum'] == 'Hazır',
      )
      .length
      .toString(),
  Icons.inventory_2,
),
                      bilgiKarti(
                        'Tamamlanan Sipariş',
                        siparisler
                            .where(
                              (siparis) =>
                                  siparis['durum'] == 'Teslim Edildi',
                            )
                            .length
                            .toString(),
                        Icons.check_circle,
                      ),
                      bilgiKarti(
                        'Toplam Müşteri',
                        musteriler.length.toString(),
                        Icons.people,
                      ),
                    ],
                  ),
                ],
              ),
            ),
          ),
        ],
      ),
    );
  }

  Widget bilgiKarti(String baslik, String sayi, IconData ikon) {
    return Container(
      width: 200,
      height: 150,
      padding: const EdgeInsets.all(20),
      decoration: BoxDecoration(
        color: Colors.white,
        borderRadius: BorderRadius.circular(12),
        boxShadow: const [
          BoxShadow(
            color: Colors.black12,
            blurRadius: 8,
            offset: Offset(0, 3),
          ),
        ],
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Icon(
            ikon,
            size: 30,
            color: Colors.blueGrey,
          ),
          const SizedBox(height: 10),
          Text(
            baslik,
            style: const TextStyle(
              fontSize: 15,
              fontWeight: FontWeight.w500,
            ),
          ),
          const Spacer(),
          Text(
            sayi,
            style: const TextStyle(
              fontSize: 25,
              fontWeight: FontWeight.bold,
            ),
          ),
        ],
      ),
    );
  }
}