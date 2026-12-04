class WasteInfo {
  final int plastic;
  final int paper;

  WasteInfo({required this.plastic, required this.paper});

  WasteInfo copyWith({int? plastic, int? paper}) {
    return WasteInfo(
      plastic: plastic ?? this.plastic,
      paper: paper ?? this.paper,
    );
  }
}
