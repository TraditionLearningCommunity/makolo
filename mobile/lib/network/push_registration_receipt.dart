/// Owner response to registration, not a permission or transport token.
/// Old servers may omit the generation; that does not authorize an unscoped
/// cleanup after local logout.
class PushRegistrationReceipt {
  const PushRegistrationReceipt({
    required this.endpointId,
    required this.generation,
  });

  final String endpointId;
  final int generation;

  static PushRegistrationReceipt? fromResponse(Map<String, dynamic> data) {
    final id = data['id'];
    final generation = data['registration_generation'];
    if (data['active'] != true ||
        id is! String ||
        id.isEmpty ||
        generation is! int ||
        generation < 1) {
      return null;
    }
    return PushRegistrationReceipt(endpointId: id, generation: generation);
  }

  Map<String, dynamic> toJson() => {
    'endpoint_id': endpointId,
    'generation': generation,
  };
}
