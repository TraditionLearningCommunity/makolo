import 'dart:io';
import 'dart:typed_data';
import 'lib/presentation/possibilities/discovery_offline_store.dart';

Uri publicUse(int n) => Uri.parse('https://makolo.example/presentation/media/uses/00000000-0000-4000-8000-${n.toString().padLeft(12, '0')}/file/');
void check(bool x,String label) { if (!x) throw StateError(label); print('PASS $label'); }
Future<void> main() async {
 final root = await Directory.systemTemp.createTemp('p47-probe-');
 try {
 final origin = Uri.parse('https://makolo.example');
 final anonymous = DiscoveryOfflineStore(rootOverride:root,trustedOrigin:origin);
 final a = DiscoveryOfflineStore(rootOverride:root,trustedOrigin:origin,profileId:'profile-a');
 final b = DiscoveryOfflineStore(rootOverride:root,trustedOrigin:origin,profileId:'profile-b');
 final manual = Uri.parse('https://makolo.example/manual.pdf');
 final guide = Uri.parse('https://makolo.example/documents/guide.pdf');
 final source = File('${root.path}/source.pdf');
 await source.writeAsBytes([1,2,3]);
 var rejected=0;
 for(final url in [manual,guide]) {
   try {await anonymous.save(url,source);} on FormatException {rejected++;}
 }
 check(rejected==2,'baseline unscoped Reader rejects both historical fixture URLs');
 check(await anonymous.retained(manual)==null,'anonymous cannot read unscoped manual');
 await a.save(manual,source);
 for(var i=1;i<=13;i++) {
  await a.retainRecognitionImage(publicUse(i),Uint8List.fromList([i]));
  await Future<void>.delayed(const Duration(milliseconds:3));
 }
 var retained=0;
 for(var i=1;i<=13;i++) {if(await a.recognizedImage(publicUse(i))!=null) retained++;}
 check(retained==DiscoveryOfflineStore.maxAutomaticImages,'automatic images still rotate at ten');
 check(await a.retained(manual)!=null,'Profile A manual survives recognition pruning');
 check(await b.retained(manual)==null,'Profile B cannot read A Reader');
 check(await anonymous.retained(manual)==null,'unscoped Reader cannot read A');
 final write=a.save(guide,source); final remove=a.remove(guide);
 await write; await remove;
 check(await a.retained(guide)==null,'serialized write then remove leaves no Reader copy');
 check(await a.retained(manual)!=null,'other Reader retained');
 final p=publicUse(13); check(await anonymous.recognizedImage(p)!=null,'published recognition remains public independent of Reader scope');
 await a.purgePrivateReader();
 check(await a.retained(manual)==null,'owner-only Reader purge works');
 check(await anonymous.recognizedImage(p)!=null,'Reader owner purge leaves public recognition');
 } finally { await root.delete(recursive:true); }
}
