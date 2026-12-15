"""Generate file metadata only. Do not bundle scenes or copy game assets."""
import hashlib,json
from pathlib import Path
from boot import GAME,PAYLOADS
from guest_inputs import FILES
from scene_bundle import PACK,PACK_SHA,ensure_bundle
import effect_inputs
ATLAS_STREAMS=["sharedassets2.assets.resS","sharedassets5.assets.resS","sharedassets8.assets.resS","sharedassets19.assets.resS","sharedassets35.assets.resS","sharedassets51.assets.resS"]
NEXT_SCENES=["sharedassets1.assets","sharedassets41.assets.resS","sharedassets68.assets.resS","sharedassets302.assets.resS"]
LEVEL1_STREAM=["sharedassets1.assets.resS"]
LEVEL70_STREAMS=[f"sharedassets{i}.assets.resS" for i in (16,17,22,37,52,56,59,66,69,70,65)]
LEVEL70_INPUTS=["level70","level70.resS","sharedassets65.assets"]+LEVEL70_STREAMS
POST_STREAMS=[f"sharedassets{i}.assets.resS" for i in (281,288,296,266)]
POST_INPUTS=["level288","level288.resS","level296","level296.resS"]+[
    f"sharedassets{i}.assets" for i in (10,101,129,266,276,288)]+POST_STREAMS
MESH_STREAMS=[f"sharedassets{i}.assets.resS" for i in (36, 42, 44, 47, 78, 243, 267, 14, 21, 25, 30, 43, 45, 49, 57, 72, 73, 75, 76, 79, 82, 92, 97, 98, 101, 105, 107, 115, 121, 122, 129, 134, 155, 156, 157, 158, 159, 160, 209, 220, 236, 270, 274, 275, 276, 283, 289, 290)]
NEXT_SWAMP_INPUTS=["level301", "level299", "level301.resS", "level299.resS", "sharedassets291.assets", "sharedassets71.assets", "sharedassets301.assets.resS", "sharedassets299.assets.resS"]+[
    f"sharedassets{i}.assets.resS" for i in (96, 64, 223, 94, 252, 272, 87, 117, 164, 162, 119, 292, 183, 216, 273, 161, 106, 196, 181, 269, 26, 221, 113, 89, 180, 219, 127, 260, 277, 71)]
OPTIONAL=["level0","sharedassets0.assets","globalgamemanagers.assets.resS","sharedassets0.assets.resS",
          "resources.assets","resources.assets.resS","level307","sharedassets307.assets","shared307.bin",
          "level2","level304","level305","sharedassets304.assets",effect_inputs.NAME]+ATLAS_STREAMS+NEXT_SCENES+LEVEL1_STREAM+["level3","level4","level5","sharedassets3.assets.resS","sharedassets4.assets",
          "level4.resS","level5.resS","sharedassets4.assets.resS",
          "level302","level302.resS","level303","sharedassets24.assets.resS","sharedassets77.assets.resS",
          "sharedassets88.assets.resS","sharedassets240.assets.resS","sharedassets303.assets.resS",
          "level8","level8.resS","sharedassets6.assets.resS","sharedassets7.assets.resS"]+LEVEL70_INPUTS+POST_INPUTS+MESH_STREAMS+NEXT_SWAMP_INPUTS
# Only the documents supplied for this session are eligible for staging.
SUPPLIED={
    "sharedassets71.assets.resS": ("oriwotw_Data/sharedassets71.assets.resS","dc26a9e2c11e65b1b186146bd37a574b22ec733d5ab18ec517fbfb88447fbce9"),
    "level301": ("oriwotw_Data/level301","f7e47f281a16fe3d3817a6e0477641bdaf331678e80a8f51c612b1b6220ac524"),
    "level299": ("oriwotw_Data/level299","e02aebbee3884cf100157bc71749974338d96701504376f67da5b5be116963fd"),
    "level301.resS": ("oriwotw_Data/level301.resS","dee667d94bb8b48cf2ec7c4ba25f00bf065b40d3404e2a99a686ae7f34358895"),
    "level299.resS": ("oriwotw_Data/level299.resS","7b5cf7a10930d691e5d0f988e2f8105088d0d9b7aead8c1f9f7bb0ed88981f58"),
    "sharedassets291.assets": ("oriwotw_Data/sharedassets291.assets","df67463498ecd64ab4d9c7452505a5e6e1f31c8f711338d7f8226dd07915ad30"),
    "sharedassets71.assets": ("oriwotw_Data/sharedassets71.assets","0ac426fcf46873b48252798668e3ac257b62f623d5ed4437e206e59b94b80463"),
    "sharedassets301.assets.resS": ("oriwotw_Data/sharedassets301.assets.resS","51654103845da9207b873216e75d6a8a3dc3a04bac7b8eedb8113cd51fd11250"),
    "sharedassets299.assets.resS": ("oriwotw_Data/sharedassets299.assets.resS","bd60c028e6f1396a8d4206266085849cce9e464b02c5256db161c495486121d1"),
    "sharedassets96.assets.resS": ("oriwotw_Data/sharedassets96.assets.resS","307f1a0aed46c9d270e1f6c012a0c8d0b4caf293ee0a961cf86414bb4826cc04"),
    "sharedassets64.assets.resS": ("oriwotw_Data/sharedassets64.assets.resS","e42880cef20f2cfd7407c4f689fe383a098df794d089343254e54c7f6782973b"),
    "sharedassets223.assets.resS": ("oriwotw_Data/sharedassets223.assets.resS","f236cb5a2b69022eda088f3cea5d2451f71d01cc973f170fac623d282b2cafb4"),
    "sharedassets94.assets.resS": ("oriwotw_Data/sharedassets94.assets.resS","9162ac807d1ceeae600d5829129ec0b8feea11b49c7a6076c4cc008a347abeea"),
    "sharedassets252.assets.resS": ("oriwotw_Data/sharedassets252.assets.resS","29c6d4df46167e9a0576beaf13b6ee366afba85909f83cd7ebf7a99507ab2d69"),
    "sharedassets272.assets.resS": ("oriwotw_Data/sharedassets272.assets.resS","8277ffe2ea84d16027ba7db57a85a105b2667f1172237b161fc77ed34b34c35c"),
    "sharedassets87.assets.resS": ("oriwotw_Data/sharedassets87.assets.resS","0efda8ba7c423acaf622b2957af370c6d6944ffef29bfa5e50904a31e330bf50"),
    "sharedassets117.assets.resS": ("oriwotw_Data/sharedassets117.assets.resS","e2fd6769894c7bbd573c44b32242c6a782c5853c2c420105dd9369a3294df0d2"),
    "sharedassets164.assets.resS": ("oriwotw_Data/sharedassets164.assets.resS","bcc3f17f904befff68a12471b530f19722131fc05a6d3bd473b04bc8050c79be"),
    "sharedassets162.assets.resS": ("oriwotw_Data/sharedassets162.assets.resS","aaab56b9c9c9835fad5de93ffe69095aab3ee56f2591adcf9a19b00d0577ed65"),
    "sharedassets119.assets.resS": ("oriwotw_Data/sharedassets119.assets.resS","b1afffeb1eacd705b4f54f832919afff861bf9b2de2e3162dd29c3d32902133d"),
    "sharedassets292.assets.resS": ("oriwotw_Data/sharedassets292.assets.resS","925eb7a5455449f2fc4862b37e4c9d22d705c95cf2690f525ea82513c53cf7d9"),
    "sharedassets183.assets.resS": ("oriwotw_Data/sharedassets183.assets.resS","84c3ba24bedead4842dad9b56e4aa331917b4cd45eddcbe39892485ec152a37f"),
    "sharedassets216.assets.resS": ("oriwotw_Data/sharedassets216.assets.resS","bef99f3a4d46a68dfc9eb8eb08d83361dc1c0a3d29d549ca57f1660cd2550813"),
    "sharedassets273.assets.resS": ("oriwotw_Data/sharedassets273.assets.resS","a0a7e629ffd88413eede0153ec45e989f4f117afc52ab1665e6bcb2438a29f17"),
    "sharedassets161.assets.resS": ("oriwotw_Data/sharedassets161.assets.resS","1291e93b5a0e5bd3aca113881668b2cf8249ed00ee71fe4d9735aff7aa8f11e0"),
    "sharedassets106.assets.resS": ("oriwotw_Data/sharedassets106.assets.resS","2a145ec88939c3396033266ad8fb74e1cc376367b7146dec8896f494faf9aad8"),
    "sharedassets196.assets.resS": ("oriwotw_Data/sharedassets196.assets.resS","458309041047fe49f1d099e11247b057d744403d0301458e8c3b9381994f7bbf"),
    "sharedassets181.assets.resS": ("oriwotw_Data/sharedassets181.assets.resS","e800fa3733bc2044bf24ea0e264f9e28156497d6ea857619085e47fecf671fa8"),
    "sharedassets269.assets.resS": ("oriwotw_Data/sharedassets269.assets.resS","fcb30b775ab54ba533e147183c8b741880dafe360155a4d7fe9a238060c0b641"),
    "sharedassets26.assets.resS": ("oriwotw_Data/sharedassets26.assets.resS","f5a734976845025007c4545b222a2a92b26d857a4c1bc3af65ff3168ad56b24c"),
    "sharedassets221.assets.resS": ("oriwotw_Data/sharedassets221.assets.resS","9b242d0d245d95bd40527f0788e9096fcb99656e386252e75c267759be5fff50"),
    "sharedassets113.assets.resS": ("oriwotw_Data/sharedassets113.assets.resS","5d3c2bbf6e40e506eac0e12e7702e2a39dc0d17bfd3405729fdbee0274dc932f"),
    "sharedassets89.assets.resS": ("oriwotw_Data/sharedassets89.assets.resS","deb51d0241b73a87670dc267a502833175aaae951d8d6d43c762ebe12942b2a2"),
    "sharedassets180.assets.resS": ("oriwotw_Data/sharedassets180.assets.resS","aa8ab03cd9df4a308b0b9e85b79b0626221af0d1723aa02cdd6f54da8de3ddaa"),
    "sharedassets219.assets.resS": ("oriwotw_Data/sharedassets219.assets.resS","535740369fc33c899137be0bbf8ec23e629f683bc9ea89d3da53e88a5953daef"),
    "sharedassets127.assets.resS": ("oriwotw_Data/sharedassets127.assets.resS","911fdfd8197338a17cfe7735718110b9abe5a9f43f12331d297f946503c2d0d8"),
    "sharedassets260.assets.resS": ("oriwotw_Data/sharedassets260.assets.resS","e17cac31c69242c234f1b0965d0f277190d6c126f3ec67d7f6d8b1bf4150530f"),
    "sharedassets277.assets.resS": ("oriwotw_Data/sharedassets277.assets.resS","b2e0ef6942a671afd463b8d293356832522df0aad592a57f9d36e57b25ed1339"),
    "sharedassets160.assets.resS": ("oriwotw_Data/sharedassets160.assets.resS","12fc45c576589ccd88b9f3031628460d96f89c8f7363cdb1f6eb19f576d84e6f"),
    "sharedassets209.assets.resS": ("oriwotw_Data/sharedassets209.assets.resS","66fd347054c3a631bb25bafb9dc17e5c68db1e12741209ffc56afd181c7e8993"),
    "sharedassets220.assets.resS": ("oriwotw_Data/sharedassets220.assets.resS","6ff38e85da6d470b1239df5d22f44d6530e63cc86edf2a0f916ab662943c815d"),
    "sharedassets236.assets.resS": ("oriwotw_Data/sharedassets236.assets.resS","4b37b6d1692e525a2946ad78574d267fd6c5158272b22294f61f5f2394612376"),
    "sharedassets270.assets.resS": ("oriwotw_Data/sharedassets270.assets.resS","88d4bb1ea4c8712e8b2d03c117a8c58fe4bfce5f114ca1614ca4cb107cf0cdc7"),
    "sharedassets274.assets.resS": ("oriwotw_Data/sharedassets274.assets.resS","e539da2ed46cc7a174c850a732203ef75c7b3620d1f9de6f65376a78f948b35a"),
    "sharedassets275.assets.resS": ("oriwotw_Data/sharedassets275.assets.resS","3720b4f9c1c6ef3d25d8eec66730ed13d0cec92136344d3ff7c1acdf2d0fdd04"),
    "sharedassets276.assets.resS": ("oriwotw_Data/sharedassets276.assets.resS","1b1e8549e573db6561a57d747555b1c7fbf749a55b25e21d2a51589ed91a4829"),
    "sharedassets283.assets.resS": ("oriwotw_Data/sharedassets283.assets.resS","ad41a7e60615597ea68103fd8d9f63f1da87aae809f8c4f3d1980723d8c05689"),
    "sharedassets289.assets.resS": ("oriwotw_Data/sharedassets289.assets.resS","b54142025641cd1dda55c1de000cb86457c8f88a96ab7861c66609819106caed"),
    "sharedassets290.assets.resS": ("oriwotw_Data/sharedassets290.assets.resS","80f2d3ae99bef38bf4fbd5857f9e0f8b734424bf9acebb9c0be43130e3daf770"),
    "sharedassets115.assets.resS": ("oriwotw_Data/sharedassets115.assets.resS","137e21db548d7f32e950b18033a07f3b6f73565b0d2e691b559d0d50b49e7368"),
    "sharedassets121.assets.resS": ("oriwotw_Data/sharedassets121.assets.resS","7e005c71397ecf05e9f49cdd85380932daad1fe9cf2702f39a7e64825ea54a4f"),
    "sharedassets122.assets.resS": ("oriwotw_Data/sharedassets122.assets.resS","1c638a48e96afd9bddd02319cf2d0f2a2f4a7a99df5ddf4875dddfaa81c91a6d"),
    "sharedassets129.assets.resS": ("oriwotw_Data/sharedassets129.assets.resS","f2d9124e3469c5f0a2bc875c32456d3e236e2a3788a59f1cf0a4bf35c516a368"),
    "sharedassets134.assets.resS": ("oriwotw_Data/sharedassets134.assets.resS","e5515adb04b2f4d7294bf4af461bd4afceb336dbba70922fab3325e3e542506d"),
    "sharedassets155.assets.resS": ("oriwotw_Data/sharedassets155.assets.resS","fde6705deed2126a5e052b4fca9c3ed738ab7b5206a8b7e15c4b5ab96ded55f4"),
    "sharedassets156.assets.resS": ("oriwotw_Data/sharedassets156.assets.resS","e6180cc75bca7fa1977b7f980ceb9e65a989034d9d596b20a7141747fcc5bb86"),
    "sharedassets157.assets.resS": ("oriwotw_Data/sharedassets157.assets.resS","93e1356e530e5949b3360d3b8fb3b25aca16afef067ef26047545489c6fdc15d"),
    "sharedassets158.assets.resS": ("oriwotw_Data/sharedassets158.assets.resS","89b08d5f6952fb635450aad810ae094feb8200057ce7ef397980b257d0b892fb"),
    "sharedassets159.assets.resS": ("oriwotw_Data/sharedassets159.assets.resS","4f5903eda6c45397ab4df588088e6dbfa755102e0c6e6a4755fca3f52a95a58b"),
    "sharedassets75.assets.resS": ("oriwotw_Data/sharedassets75.assets.resS","3ab4d667f2636a950eac85d8ad27d7f3045d4ada8a81d0c16b2a19a16e027edd"),
    "sharedassets76.assets.resS": ("oriwotw_Data/sharedassets76.assets.resS","60cdc626af5e33c50e42a9d571c1a15ad72c0c826a851924267e816f0e5e2197"),
    "sharedassets79.assets.resS": ("oriwotw_Data/sharedassets79.assets.resS","c5864ee8273d89896b36cd5cbe3a390a72b263f82c30ac23961ef52a5ab1a265"),
    "sharedassets82.assets.resS": ("oriwotw_Data/sharedassets82.assets.resS","440b8a1f67de48a0a740d6f96f0e5cd3a152b8ed4cb7f6c4d7d46a2ed6169ef2"),
    "sharedassets92.assets.resS": ("oriwotw_Data/sharedassets92.assets.resS","8a50e57dbfc2d2c5c37da9cca5d456763731420c19d5907ef98003dfc7840ddc"),
    "sharedassets97.assets.resS": ("oriwotw_Data/sharedassets97.assets.resS","970efdb651ef1b3f9f33651b67a8ac581442b9c46adb94cf8836893e0400ed40"),
    "sharedassets98.assets.resS": ("oriwotw_Data/sharedassets98.assets.resS","5ccfd0e4b6b2f6600b6acb345f1237c4dc03b661afe6ebabb8942a3d644ce19f"),
    "sharedassets101.assets.resS": ("oriwotw_Data/sharedassets101.assets.resS","79f7f82a274ac643170d4e67037c7252ae915723981de4db8b674911234567ac"),
    "sharedassets105.assets.resS": ("oriwotw_Data/sharedassets105.assets.resS","564f7ed57a65c6ca9b641fbc6f1d56426ec1a20133bbddeef974a011b2fd6864"),
    "sharedassets107.assets.resS": ("oriwotw_Data/sharedassets107.assets.resS","0dac44488581c070f7eef2068e9f71317479a7e4b9ba2e48bd12edb09d8dce85"),
    "sharedassets14.assets.resS": ("oriwotw_Data/sharedassets14.assets.resS","e745e5663413dc8f7a1cf2d9cf92706954849300fdd58161600c54290496ee16"),
    "sharedassets21.assets.resS": ("oriwotw_Data/sharedassets21.assets.resS","e976cd3a1627daca87a0ecab9388a90a48c2f016a7eaaa311d00fa90a6f375f4"),
    "sharedassets25.assets.resS": ("oriwotw_Data/sharedassets25.assets.resS","72b5f43c3416f250888a3ab6073ad7d62eab70d3d1143eae19133d3793e9872a"),
    "sharedassets30.assets.resS": ("oriwotw_Data/sharedassets30.assets.resS","cab58779174cba3eef3653fe24fb4bddc397ed6e6843932661331ad1218541be"),
    "sharedassets43.assets.resS": ("oriwotw_Data/sharedassets43.assets.resS","f4aa37c5e8202a6dec8ea0e847f7a1e5170aae455e75ef568108500f200451c1"),
    "sharedassets45.assets.resS": ("oriwotw_Data/sharedassets45.assets.resS","a1e4af35710b2665be0d2c3de462cf76cfa3ba741c53f0f36b17f125c12124a9"),
    "sharedassets49.assets.resS": ("oriwotw_Data/sharedassets49.assets.resS","27f6a42ca762f074418f6d01cbe506a3711cab00b95eec56095db6f34cf18c96"),
    "sharedassets57.assets.resS": ("oriwotw_Data/sharedassets57.assets.resS","f45066484598600b46a6cbed313badec482ee627708de77f769066372d8a6fec"),
    "sharedassets72.assets.resS": ("oriwotw_Data/sharedassets72.assets.resS","5567210d4dbfa5b0e803507051c2ae9dda93e00f4e1878730e94ac6fbdf843a0"),
    "sharedassets73.assets.resS": ("oriwotw_Data/sharedassets73.assets.resS","9df179fa60f15dda3f79e48289fe835211086d244ccfa225b7e617f09637721d"),
    "sharedassets36.assets.resS": ("oriwotw_Data/sharedassets36.assets.resS","05dbfaa98367ad1671a9f788b1c6814402eafa8ae554e04ea88268c3122d7df5"),
    "sharedassets42.assets.resS": ("oriwotw_Data/sharedassets42.assets.resS","5c372ac4914b76e4d0af58b518c8cf392c2cdf46761e7ddcb96897ac43c913d9"),
    "sharedassets44.assets.resS": ("oriwotw_Data/sharedassets44.assets.resS","df537980bc5f3bbf8b37aff136c68425747ab7c5c9a41082ddcd5f73eb617529"),
    "sharedassets47.assets.resS": ("oriwotw_Data/sharedassets47.assets.resS","8ef3f546bcfec190e270a98a8ad01cf9e6ef04596efeb7c39110b4054b0466f4"),
    "sharedassets78.assets.resS": ("oriwotw_Data/sharedassets78.assets.resS","8dafa5c2622c3a2035c772a15f74f2b3c9cd5c144b33d7d420c33a556d4a5d83"),
    "sharedassets243.assets.resS": ("oriwotw_Data/sharedassets243.assets.resS","79d5915672557fe7e8d5ce19e29ad5c1b35d93f9c45a6efdeef23c0094668786"),
    "sharedassets267.assets.resS": ("oriwotw_Data/sharedassets267.assets.resS","1e6d8f9d262f31793c86e48077e5489f247b02f3b344d43e32aeab43ba0e6bf7"),
    "sharedassets266.assets.resS": ("oriwotw_Data/sharedassets266.assets.resS","9aaf7cb79136df5e82f6bbc4a939e491f37535657154c3858ef56e0887a5050c"),
    "level288": ("oriwotw_Data/level288","f70b5696687a586c4a79fe43fa3592a2e60ee14edda232faae0534501b7a4fe6"),
    "level288.resS": ("oriwotw_Data/level288.resS","4fae151e2d908bde438203f596ff6c7437bcaf48d2ad780c5b9713ea6fe93fed"),
    "level296": ("oriwotw_Data/level296","a86858f6158cb7aec93f8546d8678edbdeb0f7967701fc8d5ffadeb95fd37386"),
    "level296.resS": ("oriwotw_Data/level296.resS","eefd44246028ae3a3b44c08d6c47b7844d5bc19c480642bda04e98124354d7cf"),
    "sharedassets10.assets": ("oriwotw_Data/sharedassets10.assets","358cd811ecf396f80a37ca28b061f0d98bd72a0e6b3de70a592bf3b7a9a97aee"),
    "sharedassets101.assets": ("oriwotw_Data/sharedassets101.assets","76e3f8a8095f901a17c3ef6b4364b40ba0cb2e68d6ad89133a16a2ff67a7a6d6"),
    "sharedassets129.assets": ("oriwotw_Data/sharedassets129.assets","0313a93622ed7627731576d2788153cf7006bdc57efcc3f194f7cf429bb2db04"),
    "sharedassets266.assets": ("oriwotw_Data/sharedassets266.assets","102f00c0be6ce3036d8696dea1551a059d363a4e86bf9a94f60b610f9c4ee158"),
    "sharedassets276.assets": ("oriwotw_Data/sharedassets276.assets","21f7383b1b12cec9ab81ae2b8ab7eece5c1a2f087beb69b16bb4d3fd43c27c86"),
    "sharedassets281.assets.resS": ("oriwotw_Data/sharedassets281.assets.resS","df6b6a72342472c9c6534485469750af9f217eed7940cf0a60a44a128a945aec"),
    "sharedassets288.assets": ("oriwotw_Data/sharedassets288.assets","2dfd8f76165c4ae1a2feb757a99058f63ba708046088bbedb4d8818c1a5d96e7"),
    "sharedassets288.assets.resS": ("oriwotw_Data/sharedassets288.assets.resS","1fc96421d84a3e20425479f6606dc9ce5d3e05accbb6def26cc186fee1066044"),
    "sharedassets296.assets.resS": ("oriwotw_Data/sharedassets296.assets.resS","dc2ccc63212ce76f25ee66511a46db02598787b5c178944431fb95fb38461cf7"),
    "sharedassets65.assets.resS": ("oriwotw_Data/sharedassets65.assets.resS","6eab0ce787726cd8bddca2d31f48349e358c35c71216fd1dfdca456de1253f46"),
    "level70": ("oriwotw_Data/level70","a877b499e4a0b5dcfcdd4d39004f442a810a2927262fd3b744859ca5b86e8aa4"),
    "level70.resS": ("oriwotw_Data/level70.resS","7781d475e50be6d5c0fc6f952822e8f09850e9b880458cb9807ba6c406613761"),
    "sharedassets65.assets": ("oriwotw_Data/sharedassets65.assets","4eb60db4d1f056b4499a73ee27fbb586e63c67548abc244a3b871abb536251cb"),
    "sharedassets16.assets.resS": ("oriwotw_Data/sharedassets16.assets.resS","7399b46196bc9c63c1359fc10ba92c9592c47868fb681cf8705b8fd9676f6d10"),
    "sharedassets17.assets.resS": ("oriwotw_Data/sharedassets17.assets.resS","0bcd851a72487206971dc6719ffbccbc74b914d5ac45415353c9f2ce5773b365"),
    "sharedassets22.assets.resS": ("oriwotw_Data/sharedassets22.assets.resS","93b840533525d5e98a5c82aaa68601063ec6b6e0dcd83ff8d5c8de3ed5891213"),
    "sharedassets37.assets.resS": ("oriwotw_Data/sharedassets37.assets.resS","8879746703cae7a702d2482febea1195edde030e675ed3c37850ad49554d4cfd"),
    "sharedassets52.assets.resS": ("oriwotw_Data/sharedassets52.assets.resS","717b61b9d3bb1de3352eff54956d5bba361fefaeac988d887c09d060d3f6f499"),
    "sharedassets56.assets.resS": ("oriwotw_Data/sharedassets56.assets.resS","6776bdeab68477cb591b07a8a5d74d97456fcc2edd1dd6d10a80adc5e640683d"),
    "sharedassets59.assets.resS": ("oriwotw_Data/sharedassets59.assets.resS","d30618473630837d7ad59a8c8ed193158a4e0e307175d489958bdccedc13b085"),
    "sharedassets66.assets.resS": ("oriwotw_Data/sharedassets66.assets.resS","9703dab161060c330f0591999594e6b58f150b4c492de186391ad075d0a24e0d"),
    "sharedassets69.assets.resS": ("oriwotw_Data/sharedassets69.assets.resS","81c6ebb454314c1729a6f2d074e969e8307c0a348668a291c5c44adfea971dbb"),
    "sharedassets70.assets.resS": ("oriwotw_Data/sharedassets70.assets.resS","6d46d223371a68eccb2c301c04f588555c193c2570b3a944d9a97310c445a839"),
    "level8": ("oriwotw_Data/level8","662e0f89150b9e915e4850db3785913b6423979886d8d2114de45774d9d2146a"),
    "level8.resS": ("oriwotw_Data/level8.resS","c3ff6ca1e549526d44bba8b621cfd2a30f157cd133d94a6051994a514b1a2b94"),
    "sharedassets6.assets.resS": ("oriwotw_Data/sharedassets6.assets.resS","03b3b6be736da90ac060ea5db0b108672382b6d5a9a8f9999e2c1e6498900969"),
    "sharedassets7.assets.resS": ("oriwotw_Data/sharedassets7.assets.resS","7a991a469107ee8818d0d7249633393a536e0cd7deb6b38a397d6a993e232934"),
    "level302": ("oriwotw_Data/level302","4730d47285ee84dbedc8e11eaff72df39c15d1275f5c66ed7256b6fe385cdc90"),
    "level302.resS": ("oriwotw_Data/level302.resS","984ae8df41c8e834bb2a81a25d9098d7a922f0197c45cb8d7004bcd7bff33963"),
    "level303": ("oriwotw_Data/level303","3588d8d3d322a9aa810eccc4227d992087f9ee1635a3845c5e972026d4630c38"),
    "sharedassets24.assets.resS": ("oriwotw_Data/sharedassets24.assets.resS","e619c884249b9d29e20971cda1f0e3ff3b7009497e434c9af2a1f01ea5b8dca4"),
    "sharedassets77.assets.resS": ("oriwotw_Data/sharedassets77.assets.resS","ccee56a499a897f48ad67c6d84f0870e19b6ba954a13d4c7f89159210de02347"),
    "sharedassets88.assets.resS": ("oriwotw_Data/sharedassets88.assets.resS","d9aee4538c7f4c8741271b6dc2b3e9937f5f206f73f04a0fd3d1853696994e0d"),
    "sharedassets240.assets.resS": ("oriwotw_Data/sharedassets240.assets.resS","782f9e8e2b668ce7bdd11e8672fa7e3f8eb5a8a478a35e62f3c7beac26194c4d"),
    "sharedassets303.assets.resS": ("oriwotw_Data/sharedassets303.assets.resS","e334699f90ddb969627c452034b1e25c7333bc9ab3bbc9a48a6eb740cce15d0f"),
    "level4.resS": ("oriwotw_Data/level4.resS","f5c2b0e46ef2a7dbb6ea8020a2888ecaef2188970c2b6adbe8a5f3c32071733a"),
    "level5.resS": ("oriwotw_Data/level5.resS","408ef8925afce0002e9c9305f5801ebe16649513632235439620ecd803d9ca5d"),
    "sharedassets4.assets.resS": ("oriwotw_Data/sharedassets4.assets.resS","9463e8a3dda8716ee06be000e3aba3affb8c9c4d2ee37f9f1964923a8814725f"),
    "level4": ("oriwotw_Data/level4","8cbf03d1f302124f9f551945e0e3712c7e057047bbd9db2e44a4b4c6191a4463"),
    "level5": ("oriwotw_Data/level5","ab735bf4e795344773f6266f4d3bff5fa5516b98fbc2447529b99a0850811fb2"),
    "sharedassets3.assets.resS": ("oriwotw_Data/sharedassets3.assets.resS","2c4cd36f902ebf8c19b12abb2f8bcdeb72f3efde0d24d9713e74802b64ec31d3"),
    "sharedassets4.assets": ("oriwotw_Data/sharedassets4.assets","360d62a641fbf88523918d7cff43bf928c1ddf706433abc1780f1e6bce9a150d"),
    "level3": ("oriwotw_Data/level3","c2d56d6ed6b54d8d5d8ee460fb3a10a2dec4346172c7f0646a2133eb0a22dd7a"),
    "level0": ("oriwotw_Data/level0","f73eeee4581775a6986f7579bee44f8054fda0862868cc219ef58b6153522d1e"),
    "sharedassets0.assets": ("oriwotw_Data/sharedassets0.assets","796033191f3830d347f38f3e17f1f21a396c3def5e1ff28732e4736bc5c27565"),
    "globalgamemanagers.assets.resS": ("oriwotw_Data/globalgamemanagers.assets.resS","af9b9702aa2f2430ba9cfe5e077698c965220a48fb283306284a494442b8372f"),
    "sharedassets0.assets.resS": ("oriwotw_Data/sharedassets0.assets.resS","4931cb9677e4d6248cdf240aa79160ac8cfeaf500a2f1626c8157e473ebf4ab9"),
    "resources.assets": ("oriwotw_Data/resources.assets","533f90c72525cbb0aad29e4ea835ecc0dcaa4f3a4e8284d7d984a5ecafa7dabc"),
    "resources.assets.resS": ("oriwotw_Data/resources.assets.resS","b839cfa7cb2e7ce3b282a23b65f95b89b7097963eefc79e4881789a33ba9afce"),
    "level307": ("oriwotw_Data/level307","c7310b17b6d9bbee90705b013a008269564971a1d648c8b88525ec4f58fc91b1"),
    "sharedassets307.assets": ("oriwotw_Data/sharedassets307.assets","9bbc2b5a6bbc139a83c620c593f2368e2309877a0db181ea87ae4ef0db1c0201"),
    "level2": ("oriwotw_Data/level2","d3d73db5998fe10fb9afacdf108fe842691355c65ad8690a7bfc9c03dcd27f99"),
    "level304": ("oriwotw_Data/level304","7917376de06f1af6a133f355dc32ba5a596f8e14c7cf0ed68d5ccaf49cfc64ee"),
    "level305": ("oriwotw_Data/level305","a8cf1bf00b3fdcd8022a7a239d123472ad35696407cea7fb5e83b29c4cae90ae"),
    "sharedassets304.assets": ("oriwotw_Data/sharedassets304.assets","b5edb7967ceb1d1b7c29da205bd3f590197ffee7db088fbc9d3563f34444319d"),
    "shared307.bin": (PACK,PACK_SHA),
    "sharedassets1.assets.resS": ("oriwotw_Data/sharedassets1.assets.resS","558ffadfa4bb217a52e57e6d6d04072c3451a5f4b2ace7d829bfbf9d89734e35"),
    "sharedassets1.assets": ("oriwotw_Data/sharedassets1.assets","250e4fe92ad8b14b5386a84bee75f8c8b1cf921e7ad0c321b7ad8b2940994a06"),
    "sharedassets41.assets.resS": ("oriwotw_Data/sharedassets41.assets.resS","d29484619b5ee0d2acb80f9a114e999d4eaceefb4df3316f961576984de2b046"),
    "sharedassets68.assets.resS": ("oriwotw_Data/sharedassets68.assets.resS","08af74f2d257f70ccccd4add78b7e3d69e7e5d3c04966359cba9eb82dcd4b9f1"),
    "sharedassets302.assets.resS": ("oriwotw_Data/sharedassets302.assets.resS","721fd0390ca8ed2d4600d6968c03a2679bfe66e8b5d2a5a3a002a39cd0881649"),
    "sharedassets2.assets.resS": ("oriwotw_Data/sharedassets2.assets.resS","b66908d6c5e582fc43cc04548a9835a6571aa665149de1c112d0520f5c15a231"),
    "sharedassets5.assets.resS": ("oriwotw_Data/sharedassets5.assets.resS","0c6c893f67461742f8813a057e5d77aff6134765b56bda7ba346e8415ddc679c"),
    "sharedassets8.assets.resS": ("oriwotw_Data/sharedassets8.assets.resS","3fa7861419a26fe695abe24c5f00746640b51849487e45718d4a57def4b47256"),
    "sharedassets19.assets.resS": ("oriwotw_Data/sharedassets19.assets.resS","1a6a97338abafd7828d104e6902fdbf4aed87d697eddd3f8297dc259b6b03d18"),
    "sharedassets35.assets.resS": ("oriwotw_Data/sharedassets35.assets.resS","987f252b3cac5f60c3cbcf2cadbaf5042e3e4fc82a1591c54f7a113cc18d5765"),
    "sharedassets51.assets.resS": ("oriwotw_Data/sharedassets51.assets.resS","f2188c103f7fa3a9c401c242801393d1bc55218980ac6e338f02d291a20e2aa7"),
}
SUPPLIED.update(effect_inputs.registered())
def digest(file):
    with file.open("rb") as stream:
        sha=hashlib.sha256()
        for chunk in iter(lambda:stream.read(1048576),b""):sha.update(chunk)
        return sha.hexdigest()

def supplied_paths(phone):
    folder="/sdcard/Android/data/com.poiopro.orinative/files/"
    present=set(phone("shell","ls","-1a",folder).splitlines())
    result=[]
    pending=[]
    for name in OPTIONAL:
        if name not in SUPPLIED:
            result.append("-")
            continue
        rel,sha=SUPPLIED[name]
        if name=="shared307.bin":ensure_bundle()
        path=GAME/rel
        if digest(path)!=sha:raise RuntimeError("Build mismatch: "+name)
        target=folder+name
        if name not in present:pending.append((path,target,sha))
        elif phone("shell","sha256sum",target).split()[0]!=sha:raise RuntimeError("Unexpected device file: "+name)
        result.append(target)
    for path,target,sha in pending:
        phone("push",path,target)
        if phone("shell","sha256sum",target).split()[0]!=sha:raise RuntimeError("Transfer mismatch: "+target)
    return result

def decode_scene_stats(stats,count):
    """Restore a single Python mask from the positive 63-bit JNI words."""
    words=(count+62)//63
    if count<=0 or len(stats)!=4+words+count:
        raise ValueError("Scene counter count mismatch")
    mask=0
    for i,word in enumerate(stats[4:4+words]):
        if not 0<=word<1<<min(63,count-i*63):
            raise ValueError("Invalid scene mask")
        mask|=word<<(63*i)
    return stats[:4]+[mask]+stats[4+words:]

def check_compiled_inputs(out):
    # An added effect file requires both DEX metadata and a matching native size table.
    code=(out/"classes.dex").read_bytes()
    java=(out/"Inputs.java").read_text()
    values=json.loads("["+java.split("hashes={",1)[1].split("}",1)[0]+"]")
    sizes=json.loads("["+java.split("sizes={",1)[1].split("}",1)[0]+"]")
    native=json.loads("["+(out/"scene_sizes.h").read_text().split("={",1)[1].split("}",1)[0]+"]")
    if (len(values)!=8+len(OPTIONAL) or len(sizes)!=len(values) or native!=sizes[8:]):
        raise RuntimeError("Tabela de arquivos divergente. Recompile o APK.")
    if SUPPLIED.get(effect_inputs.NAME,(None,None))[1]==effect_inputs.SOURCE_SHA:
        sha=effect_inputs.verified_preview()
        if sha not in java or sha.encode() not in code:
            raise RuntimeError("Teste de som divergente. Recompile o APK.")
    for i,name in enumerate(OPTIONAL,8):
        want=SUPPLIED.get(name,(None,""))[1]
        if (values[i]!=want or bool(want)!=(sizes[i]>0) or name.encode() not in code
                or (want and want.encode() not in code)):
            raise RuntimeError("Lista de arquivos alterada. Recompile o APK para "+name)

def generate(out):
    files=[(Path(rel).name,rel,sha) for rel,sha,*_ in PAYLOADS.values()]
    files += [(name,rel,sha) for name,(rel,sha) in FILES.items()]
    files += [(n,*SUPPLIED.get(n,(None,None))) for n in OPTIONAL]
    names=[];sizes=[];hashes=[]
    for name,rel,want in files:
        if rel is None:
            names.append(name);sizes.append(0);hashes.append("")
            continue
        if name=="shared307.bin":ensure_bundle()
        file=GAME/rel
        sha=digest(file)
        if want and want!=sha:raise RuntimeError("Build mismatch: "+name)
        names.append(name);sizes.append(file.stat().st_size);hashes.append(sha)
    assert len(names)==8+len(OPTIONAL)
    def array(values):return "{"+",".join(map(json.dumps,values))+"}"
    (out/"scene_sizes.h").write_text("static const unsigned expected_sizes[]="+array(sizes[-len(OPTIONAL):])+";\n")
    text="package com.poiopro.orinative;\nfinal class Inputs {\n"
    text+="static final String[] names="+array(names)+", hashes="+array(hashes)+";\n"
    text+="static final int[] sizes="+array(sizes)+";\n"
    rel,want=SUPPLIED.get(effect_inputs.NAME,(None,None))
    sha,ends=effect_inputs.prepare(GAME/rel) if want==effect_inputs.SOURCE_SHA else ("",[])
    text+="static final String effectHash="+json.dumps(sha)+", effectFile="+json.dumps(effect_inputs.PREVIEW.name)+";\n"
    text+="static final int[] effectEnds="+array(ends)+";\n}\n"
    (out/"Inputs.java").write_text(text)
