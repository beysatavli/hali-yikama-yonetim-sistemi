import 'package:flutter/material.dart';
import 'veriler.dart';

class Musteriler extends StatefulWidget {
  const Musteriler({super.key});

  @override
  State<Musteriler> createState() => _MusterilerState();
}

class _MusterilerState extends State<Musteriler> {

  void musteriEkle() {
    final adSoyadController = TextEditingController();
    final telefonController = TextEditingController();
    final adresController = TextEditingController();

    showDialog(
      context: context,
      builder: (context) {
        return AlertDialog(
          title: const Text('Yeni Müşteri Ekle'),
          content: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              TextField(
                controller: adSoyadController,
                decoration: const InputDecoration(
                  labelText: 'Ad Soyad',
                  border: OutlineInputBorder(),
                ),
              ),
              const SizedBox(height: 15),
              TextField(
                controller: telefonController,
                decoration: const InputDecoration(
                  labelText: 'Telefon',
                  border: OutlineInputBorder(),
                ),
              ),
              const SizedBox(height: 15),
              TextField(
                controller: adresController,
                decoration: const InputDecoration(
                  labelText: 'Adres',
                  border: OutlineInputBorder(),
                ),
              ),
            ],
          ),
          actions: [
            ElevatedButton(
              onPressed: () {
                if (adSoyadController.text.trim().isEmpty) {
                  return;
                }

                setState(() {
                  musteriler.add({
                    'adSoyad': adSoyadController.text.trim(),
                    'telefon': telefonController.text.trim(),
                    'adres': adresController.text.trim(),
                  });
                });

                Navigator.pop(context);
              },
              child: const Text('Kaydet'),
            ),
            TextButton(
              onPressed: () {
                Navigator.pop(context);
              },
              child: const Text('Kapat'),
            ),
          ],
        );
      },
    );
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: const Text('Müşteriler'),
      ),
      body: Padding(
        padding: const EdgeInsets.all(30),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            const Text(
              'Müşteri Yönetimi',
              style: TextStyle(
                fontSize: 30,
                fontWeight: FontWeight.bold,
              ),
            ),
            const SizedBox(height: 25),

            ElevatedButton.icon(
              onPressed: musteriEkle,
              icon: const Icon(Icons.add),
              label: const Text('Yeni Müşteri Ekle'),
            ),

            const SizedBox(height: 30),

            Expanded(
              child: Card(
                child: musteriler.isEmpty
                    ? const Center(
                        child: Text(
                          'Henüz müşteri bulunmuyor.',
                          style: TextStyle(
                            fontSize: 18,
                            color: Colors.grey,
                          ),
                        ),
                      )
                    : ListView.builder(
                        itemCount: musteriler.length,
                        itemBuilder: (context, index) {
                          final musteri = musteriler[index];

                          return ListTile(
  leading: const Icon(Icons.person),
  title: Text(musteri['adSoyad'] ?? ''),
  subtitle: Text(
    'Telefon: ${musteri['telefon'] ?? ''}\n'
    'Adres: ${musteri['adres'] ?? ''}',
  ),
  trailing: Row(
  mainAxisSize: MainAxisSize.min,
  children: [
    IconButton(
  icon: const Icon(Icons.edit),
  onPressed: () {
    final adController = TextEditingController(
      text: musteri['adSoyad'],
    );
    final telefonController = TextEditingController(
      text: musteri['telefon'],
    );
    final adresController = TextEditingController(
      text: musteri['adres'],
    );

    showDialog(
      context: context,
      builder: (context) {
        return AlertDialog(
          title: const Text('Müşteriyi Düzenle'),
          content: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              TextField(
                controller: adController,
                decoration: const InputDecoration(
                  labelText: 'Ad Soyad',
                  border: OutlineInputBorder(),
                ),
              ),
              const SizedBox(height: 15),
              TextField(
                controller: telefonController,
                decoration: const InputDecoration(
                  labelText: 'Telefon',
                  border: OutlineInputBorder(),
                ),
              ),
              const SizedBox(height: 15),
              TextField(
                controller: adresController,
                decoration: const InputDecoration(
                  labelText: 'Adres',
                  border: OutlineInputBorder(),
                ),
              ),
            ],
          ),
          actions: [
            TextButton(
              onPressed: () {
                Navigator.pop(context);
              },
              child: const Text('İptal'),
            ),
            ElevatedButton(
              onPressed: () {
                setState(() {
                  musteriler[index] = {
                    'adSoyad': adController.text,
                    'telefon': telefonController.text,
                    'adres': adresController.text,
                  };
                });

                Navigator.pop(context);
              },
              child: const Text('Kaydet'),
            ),
          ],
        );
      },
    );
  },
),
    IconButton(
  icon: const Icon(Icons.delete),
  onPressed: () {
    showDialog(
      context: context,
      builder: (context) {
        return AlertDialog(
          title: const Text('Müşteriyi Sil'),
          content: const Text(
            'Bu müşteriyi silmek istediğinize emin misiniz?',
          ),
          actions: [
            TextButton(
              onPressed: () {
                Navigator.pop(context);
              },
              child: const Text('İptal'),
            ),
            ElevatedButton(
              onPressed: () {
                setState(() {
                  musteriler.removeAt(index);
                });
                Navigator.pop(context);
              },
              child: const Text('Sil'),
            ),
          ],
        );
      },
    );
  },
),
],
),
);
                        },
                      ),
              ),
            ),
          ],
        ),
      ),
    );
  }
}