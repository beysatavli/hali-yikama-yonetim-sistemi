import 'package:material_ui/material_ui.dart';

import '../models/vendor.dart';
import '../models/extra_service.dart';
import '../models/feedback.dart';
import '../services/api_service.dart';
import '../theme.dart';
import '../widgets/featured_badge.dart';
import '../widgets/notification_bell.dart';
import '../widgets/soft.dart';
import 'vendor_detail_screen.dart';
import 'vendor_search_screen.dart';

class VendorListScreen extends StatefulWidget {
  final String userName;

  const VendorListScreen({super.key, required this.userName});

  @override
  State<VendorListScreen> createState() => _VendorListScreenState();
}

class _VendorListScreenState extends State<VendorListScreen> {
  final _api = api;
  final _pageController = PageController(viewportFraction: 0.82);
  int _currentPage = 0;
  final _scrollController = ScrollController();
  bool _collapsed = false; // true once the photo has scrolled away
  final _extrasFutures = <int, Future<List<ExtraService>>>{};
  final _reviewsFutures = <int, Future<List<Review>>>{};
  final _areasFutures = <int, Future<List<ServiceArea>>>{};
  late Future<List<Vendor>> _vendorsFuture; // late promises dart "I'll give this value before it's used just not on this line". gets its value in initState

  @override
  void initState() {
    // runs once before build when the screen is first created
    super.initState();
    _vendorsFuture = _api.getVendors(); // getVendors is called here instead of build, so that it doesn't send a new request everytime the screen redraws
    _scrollController.addListener(() {
      final collapsed = _scrollController.offset > 90;
      if (collapsed != _collapsed) setState(() => _collapsed = collapsed);
    });
  }

  @override
  Widget build(BuildContext context) {
    return FutureBuilder<List<Vendor>>(
      //you give a future and it rebuilds the screen automatically as the future progresses
      future: _vendorsFuture,
      builder: ((context, snapshot) {
        //runs everytime the state changes
        if (snapshot.connectionState == ConnectionState.waiting) {
          //still loading so show a spinner
          return const Center(child: CircularProgressIndicator());
        }

        if (snapshot.hasError) {
          //thrown by future, server off or api exception
          return Center(
            child: Column(
              mainAxisSize: MainAxisSize
                  .min, //makes the column only as tall as its children
              children: [
                const Text('Firmalar yüklenemedi.'), //show error
                const SizedBox(height: 10),
                TextButton(
                  // retry button
                  onPressed: () {
                    setState(() {
                      _vendorsFuture = _api.getVendors();
                    });
                  },
                  child: const Text('Tekrar dene'),
                ),
              ],
            ),
          );
        }

        final vendors = snapshot.data!;
        if (vendors.isEmpty) {
          return const Center(child: Text('Henüz firma yok.'));
        }

        return CustomScrollView(
          controller: _scrollController,
          slivers: [
            SliverAppBar(
              pinned: true, // the bar stays at the top when collapsed
              expandedHeight: 200, // height of the photo area when fully open
              toolbarHeight: 72,
              centerTitle: false,
              titleSpacing: 20,
              backgroundColor: AppColors.appBar,
              foregroundColor: AppColors.appBarText,
              actions: const [
                Padding(
                  padding: EdgeInsets.only(right: 20),
                  child: NotificationBell(),
                ),
              ],
              title: AnimatedOpacity(
                opacity: _collapsed ? 1 : 0,
                duration: const Duration(milliseconds: 50),
                child: Text(
                  'Firmalar',
                  style: serifStyle.copyWith(
                    fontSize: 32,
                    fontWeight: FontWeight.normal,
                    color: AppColors.appBarText,
                  ),
                ),
              ),
              flexibleSpace: FlexibleSpaceBar(
                background: Image.asset(
                  'assets/images/home_header.jpg',
                  fit: BoxFit.cover,
                ),
              ),
              bottom: const SheetEdge(),
            ),
            SliverToBoxAdapter(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Padding(
                    padding: const EdgeInsets.fromLTRB(24, 0, 24, 16),
                    child: Text(
                      'Hoş geldin, ${widget.userName.split(' ').first}!',
                      style: const TextStyle(
                        fontSize: 28,
                        fontWeight: FontWeight.bold,
                      ),
                    ),
                  ),
                  Padding(
                    padding: const EdgeInsets.fromLTRB(24, 0, 24, 16),
                    child: TextField(
                      readOnly: true,
                      decoration: const InputDecoration(
                        hintText: 'Firma ara veya filtrele',
                        prefixIcon: Icon(Icons.search),
                      ),
                      onTap: () => Navigator.of(context).push(
                        MaterialPageRoute(
                          builder: (_) => const VendorSearchScreen(),
                        ),
                      ),
                    ),
                  ),
                  SizedBox(
                    height: 340,
                    child: PageView.builder(
                      controller: _pageController,
                      itemCount: vendors.length,
                      onPageChanged: (index) =>
                          setState(() => _currentPage = index),
                      itemBuilder: (context, index) => _buildVendorPage(
                        vendors[index],
                        index == _currentPage,
                      ),
                    ),
                  ),
                  const SizedBox(height: 16),
                  Row(
                    mainAxisAlignment: MainAxisAlignment.center,
                    children: [
                      for (var i = 0; i < vendors.length; i++)
                        AnimatedContainer(
                          duration: const Duration(milliseconds: 250),
                          margin: const EdgeInsets.symmetric(horizontal: 4),
                          width: i == _currentPage ? 22 : 8,
                          height: 8,
                          decoration: BoxDecoration(
                            color: i == _currentPage
                                ? AppColors.selected
                                : AppColors.selected.withValues(alpha: 0.3),
                            borderRadius: BorderRadius.circular(4),
                          ),
                        ),
                    ],
                  ),
                  const Padding(
                    padding: EdgeInsets.fromLTRB(24, 32, 24, 8),
                    child: Text(
                      'Tüm Firmalar',
                      style: TextStyle(
                        fontSize: 20,
                        fontWeight: FontWeight.bold,
                      ),
                    ),
                  ),
                ],
              ),
            ),
            SliverPadding(
              padding: const EdgeInsets.fromLTRB(20, 0, 20, 24),
              sliver: SliverList.builder(
                itemCount: vendors.length,
                itemBuilder: (context, index) {
                  return _buildVendorCard(vendors[index]);
                },
              ),
            ),
          ],
        );
      }),
    );
  }

  // photo on top with the rating, white box over its bottom edge
  Widget _buildVendorCard(Vendor vendor) {
    return Padding(
      padding: const EdgeInsets.only(bottom: 16),
      child: GestureDetector(
        onTap: () => Navigator.of(context).push(
          MaterialPageRoute(builder: (_) => VendorDetailScreen(vendor: vendor)),
        ),
        child: Stack(
          children: [
            Positioned(
              top: 0,
              left: 0,
              right: 0,
              height: 140,
              child: ClipRRect(
                borderRadius: const BorderRadius.vertical(
                  top: Radius.circular(20),
                ),
                // TODO: later load the company's own photo with Image.network
                child: Image.asset(
                  'assets/images/vendor_header.jpg',
                  fit: BoxFit.cover,
                ),
              ),
            ),
            Positioned(top: 12, right: 12, child: _buildRatingPill(vendor)),
            Padding(
              padding: const EdgeInsets.only(top: 100),
              child: Container(
                padding: const EdgeInsets.all(16),
                decoration: BoxDecoration(
                  color: Colors.white,
                  borderRadius: BorderRadius.circular(20),
                ),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Row(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        CircleAvatar(
                          radius: 26,
                          backgroundColor: AppColors.avatar,
                          child: Text(
                            vendor.companyName[0],
                            style: const TextStyle(
                              fontSize: 22,
                              fontWeight: FontWeight.bold,
                              color: Colors.white,
                            ),
                          ),
                        ),
                        const SizedBox(width: 14),
                        Expanded(
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              Text(
                                vendor.companyName,
                                maxLines: 2,
                                overflow: TextOverflow.ellipsis,
                                style: const TextStyle(
                                  fontSize: 17,
                                  fontWeight: FontWeight.bold,
                                ),
                              ),
                              if (vendor.isFeatured) ...[
                                const SizedBox(height: 4),
                                const FeaturedBadge(),
                              ],
                              if (vendor.description != null)
                                Text(
                                  vendor.description!,
                                  maxLines: 1,
                                  overflow: TextOverflow.ellipsis,
                                  style: const TextStyle(color: Colors.black54),
                                ),
                              const SizedBox(height: 4),
                              _buildLocation(vendor),
                            ],
                          ),
                        ),
                        const Icon(Icons.chevron_right),
                      ],
                    ),
                    const SizedBox(height: 12),
                    _buildExtras(vendor),
                  ],
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }

  Widget _buildRatingPill(Vendor vendor) {
    final future = _reviewsFutures.putIfAbsent(
      vendor.id,
      () => _api.getReviews(vendor.id),
    );

    return FutureBuilder<List<Review>>(
      future: future,
      builder: (context, snapshot) {
        final reviews = snapshot.data ?? [];
        final average = averageRating(reviews);
        return Container(
          padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 5),
          decoration: BoxDecoration(
            color: Colors.white,
            borderRadius: BorderRadius.circular(16),
          ),
          child: Row(
            mainAxisSize: MainAxisSize.min,
            children: [
              Icon(
                average == null ? Icons.star_outline : Icons.star,
                size: 16,
                color: AppColors.deep,
              ),
              const SizedBox(width: 4),
              Text(
                average == null
                    ? 'Yeni'
                    : '${average.toStringAsFixed(1)} (${reviews.length} yorum)',
                style: const TextStyle(
                  fontSize: 12,
                  fontWeight: FontWeight.w600,
                ),
              ),
            ],
          ),
        );
      },
    );
  }

  // district / city, the first service area stands in for the firm's location
  Widget _buildLocation(Vendor vendor) {
    final future = _areasFutures.putIfAbsent(
      vendor.id,
      () => _api.getServiceAreas(vendor.id),
    );

    return FutureBuilder<List<ServiceArea>>(
      future: future,
      builder: (context, snapshot) {
        final areas = snapshot.data ?? [];
        if (areas.isEmpty) return const SizedBox.shrink();
        return Row(
          children: [
            const Icon(
              Icons.location_on_outlined,
              size: 16,
              color: AppColors.deep,
            ),
            const SizedBox(width: 4),
            Flexible(
              child: Text(
                '${areas.first.districtName} / ${areas.first.cityName}',
                maxLines: 1,
                overflow: TextOverflow.ellipsis,
                style: const TextStyle(fontSize: 13),
              ),
            ),
          ],
        );
      },
    );
  }

  Widget _buildVendorPage(Vendor vendor, bool isCurrent) {
    return AnimatedPadding(
      duration: const Duration(milliseconds: 250),
      padding: EdgeInsets.symmetric(
        horizontal: 8,
        vertical: isCurrent ? 0 : 24, //gives focus effect
        // vertical: 0, //no focus effect
      ),
      child: Card(
        clipBehavior: Clip.antiAlias,
        child: InkWell(
          onTap: () => Navigator.of(context).push(
            MaterialPageRoute(
              builder: (_) => VendorDetailScreen(vendor: vendor),
            ),
          ),
          child: Padding(
            padding: const EdgeInsets.all(20),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Row(
                  children: [
                    CircleAvatar(
                      radius: 24,
                      backgroundColor: AppColors.avatar,
                      child: Text(
                        vendor.companyName[0],
                        style: const TextStyle(
                          fontSize: 20,
                          fontWeight: FontWeight.bold,
                          color: Colors.white,
                        ),
                      ),
                    ),
                    const SizedBox(width: 12),
                    Expanded(
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Text(
                            vendor.companyName,
                            maxLines: 2,
                            overflow: TextOverflow.ellipsis,
                            style: const TextStyle(
                              fontSize: 20,
                              fontWeight: FontWeight.bold,
                            ),
                          ),
                          if (vendor.isFeatured) ...[
                            const SizedBox(height: 4),
                            const FeaturedBadge(),
                          ],
                        ],
                      ),
                    ),
                  ],
                ),
                const SizedBox(height: 10),
                Text(
                  vendor.description ?? '',
                  maxLines: 2,
                  overflow: TextOverflow.ellipsis,
                  style: const TextStyle(color: Colors.black54),
                ),
                const SizedBox(height: 12),
                _buildExtras(vendor),
                const Spacer(),
                _buildRating(vendor),
                const SizedBox(height: 12),
                Row(
                  children: [
                    const Icon(
                      Icons.shopping_bag_outlined,
                      color: AppColors.icon,
                    ),
                    const SizedBox(width: 6),
                    Text(
                      'Min. ${vendor.minimumOrderAmount.toStringAsFixed(0)} TL',
                      style: const TextStyle(fontWeight: FontWeight.w600),
                    ),
                    const Spacer(),
                    const Icon(Icons.arrow_forward, color: AppColors.icon),
                  ],
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }

  Widget _buildRating(Vendor vendor) {
    final future = _reviewsFutures.putIfAbsent(
      vendor.id,
      () => _api.getReviews(vendor.id),
    );

    return FutureBuilder<List<Review>>(
      future: future,
      builder: (context, snapshot) {
        final reviews = snapshot.data ?? [];
        final average = averageRating(reviews);
        return Row(
          children: [
            Icon(
              average == null ? Icons.star_outline : Icons.star,
              size: 18,
              color: AppColors.star,
            ),
            const SizedBox(width: 4),
            Text(
              average == null
                  ? 'Henüz değerlendirme yok'
                  : '${average.toStringAsFixed(1)} (${reviews.length})',
              style: const TextStyle(fontSize: 13, color: Colors.black54),
            ),
          ],
        );
      },
    );
  }

  Widget _buildExtras(Vendor vendor) {
    final future = _extrasFutures.putIfAbsent(
      vendor.id,
      () => _api.getExtraServices(vendor.id),
    );
    const small = TextStyle(fontSize: 12, color: Colors.black54);

    return FutureBuilder<List<ExtraService>>(
      future: future,
      builder: (context, snapshot) {
        if (snapshot.connectionState == ConnectionState.waiting) {
          return const Text('Ek hizmetler yükleniyor...', style: small);
        }
        if (snapshot.hasError) {
          return const SizedBox.shrink();
        }
        final services = snapshot.data!;
        if (services.isEmpty) {
          return const Text('Ek hizmet yok', style: small);
        }
        final shown = services.take(2).toList();
        final hidden = services.length - shown.length;

        return Wrap(
          spacing: 6,
          runSpacing: 6,
          children: [
            for (final service in shown)
              ConstrainedBox(
                constraints: const BoxConstraints(maxWidth: 150),
                child: _buildPill(service.name),
              ),
            if (hidden > 0) _buildPill('+$hidden'),
          ],
        );
      },
    );
  }

  Widget _buildPill(String text) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
      decoration: BoxDecoration(
        color: AppColors.tag.withValues(alpha: 0.12),
        borderRadius: BorderRadius.circular(12),
      ),
      child: Text(
        text,
        maxLines: 1,
        overflow: TextOverflow.ellipsis,
        style: const TextStyle(fontSize: 12, color: AppColors.tag),
      ),
    );
  }

  @override
  void dispose() {
    _pageController.dispose();
    _scrollController.dispose();
    super.dispose();
  }
}
