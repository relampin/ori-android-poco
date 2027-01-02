"""Verify launch flags and preservation of an active session without invoking ADB."""
import unittest
from unittest.mock import Mock, patch

import poco_reuse


class LaunchTests(unittest.TestCase):
    def test_explicit_title_cooldown(self):
        for suffix, height in (("-pgo-train",None),("-pgo-use",720),("-pgo-use",1080),
                               ("",None),("-apa",None),("-pgo-use",None)):
            phone=Mock(side_effect=["showing=false","versionName=0.20.56"+suffix,"","Status: ok","2345"])
            pair=(phone,{"model":"2311DRK48I"})
            if suffix=="-pgo-train" or height:
                poco_reuse.start("resources-wide",connected=pair,paired=height,cool_title=True)
                self.assertIn("pgoCoolTitle",phone.call_args_list[3].args)
            else:
                with self.assertRaises(ValueError):
                    poco_reuse.start("resources-wide",connected=pair,cool_title=True)
                self.assertEqual(phone.call_count,3)

    def test_paired_resolution(self):
        for height in (720,1080):
            phone=Mock(side_effect=["showing=false","versionName=0.20.56-pgo-use","","Status: ok","2345"])
            pair=(phone,{"model":"2311DRK48I"})
            poco_reuse.start("resources-wide",connected=pair,paired=height)
            args=phone.call_args_list[3].args
            self.assertIn("pgoCompare",args)
            self.assertNotIn("pgoCoolTitle",args)
            for flag in ("fullhd","pool8"):
                self.assertEqual(flag in args,height==1080)
            self.assertNotIn("pgoTraining",args)
        for mode,suffix in (("resources-wide","-pgo-train"),("resources-base","-pgo-use"),
                            ("resources-wide",""),("resources-wide-timing","-pgo-use")):
            phone=Mock(side_effect=["showing=false","versionName=0.20.56"+suffix])
            with self.assertRaises(ValueError):
                poco_reuse.start(mode,connected=(phone,{"model":"2311DRK48I"}),paired=1080)

    def test_057_startup_is_explicit_and_fullhd_only(self):
        for version,height,cool,enabled in (
                ("0.20.57-pgo-use",1080,True,True),
                ("0.20.57-pgo-use",1080,True,False),
                ("0.20.57-pgo-use",720,True,True),
                ("0.20.57-pgo-use",1080,False,True),
                ("0.20.57",1080,True,True),
                ("0.20.56-pgo-use",1080,True,True)):
            phone=Mock(side_effect=["showing=false","versionName="+version,"","Status: ok","2345"])
            kwargs=dict(connected=(phone,{"model":"2311DRK48I"}),paired=height,cool_title=cool,
                        startup_present=enabled)
            if version!="0.20.57-pgo-use" or height!=1080 or not cool:
                with self.assertRaises(ValueError):
                    poco_reuse.start("resources-wide",**kwargs)
                self.assertEqual(phone.call_count,2)
                continue
            poco_reuse.start("resources-wide",**kwargs)
            flags=phone.call_args_list[3].args
            self.assertEqual("startupPresent" in flags,enabled)
            for key in ("fullhd","pool8","pgoCompare","pgoCoolTitle","reusepresent"):
                self.assertIn(key,flags)

    def test_screen_rest_is_separate_and_needs_api_34(self):
        for height, cool, present, sdk in ((720,True,False,36),(1080,False,False,36),
                                          (1080,True,True,36),(1080,True,False,33),
                                          (1080,True,False,34)):
            phone=Mock(side_effect=["showing=false","versionName=0.20.57-pgo-use",
                                    str(sdk),"","Status: ok","2345"])
            kwargs=dict(connected=(phone,{"model":"2311DRK48I"}),paired=height,
                        cool_title=cool,screen_rest=True,startup_present=present)
            if sdk<34 or height!=1080 or not cool or present:
                with self.assertRaises(ValueError):
                    poco_reuse.start("resources-wide",**kwargs)
                self.assertLessEqual(phone.call_count,3)
                continue
            poco_reuse.start("resources-wide",**kwargs)
            flags=phone.call_args_list[4].args
            self.assertIn("pgoScreenRest",flags)
            self.assertNotIn("startupPresent",flags)

    def launch(self,mode,answers):
        phone=Mock(side_effect=answers)
        with patch.object(poco_reuse,"device",return_value=(phone,{"model":"2311DRK48I"})):
            poco_reuse.start(mode)
        return phone.call_args_list

    def test_logic_batches(self):
        with self.assertRaises(SystemExit):
            self.launch("logic-compare",["showing=false","versionName=0.20.54",""])
        args=self.launch("logic-compare",["showing=false","versionName=0.20.55","","Status: ok","2345"])[3].args
        self.assertEqual(args[args.index("logicbatch")+1],"compare")
        self.assertIn("resourcetiming",args)
        self.assertEqual(args[args.index("resources")+1],"base")
        for mode,(batch,unit,timing) in poco_reuse.LOGIC_BATCHES.items():
            with self.assertRaises(SystemExit):
                self.launch(mode,["showing=false","versionName=0.20.53",""])
            args=self.launch(mode,["showing=false","versionName=0.20.54","","Status: ok","2345"])[3].args
            self.assertEqual(args[args.index("logicbatch")+1],batch)
            self.assertEqual(args[args.index("nativejobs")+1],"logicsteady")
            self.assertEqual(args[args.index("resources")+1],"base")
            self.assertEqual("resourcetiming" in args,timing)
            self.assertNotIn("workercost",args)
        args=self.launch("resources-base",["showing=false","versionName=0.20.54","","Status: ok","2345"])[3].args
        self.assertNotIn("logicbatch",args)

    def test_056_training_is_explicit(self):
        for suffix in ("","-apa","-pgo-use","-pgo-train"):
            version="versionName=0.20.56"+suffix
            args=self.launch("resources-wide",["showing=false",version,"","Status: ok","2345"])[3].args
            self.assertEqual("pgoTraining" in args,suffix=="-pgo-train")
            self.assertEqual(args[args.index("logicbatch")+1],"wide")
            if suffix:
                with self.assertRaises(SystemExit):
                    self.launch("reuse",["showing=false",version])

    def test_resource_variants(self):
        for name,(variant,timing) in poco_reuse.RESOURCE_MODES.items():
            with self.assertRaises(SystemExit):
                self.launch(name,["showing=false","versionName=0.20.51",""])
            args=self.launch(name,["showing=false","versionName=0.20.52","","Status: ok","2345"])[3].args
            current=self.launch(name,["showing=false","versionName=0.20.53","","Status: ok","2345"])[3].args
            self.assertEqual(current,args)
            self.assertEqual(args[args.index("resources")+1],variant)
            self.assertEqual(args[args.index("nativejobs")+1],"logicsteady")
            self.assertEqual("resourcetiming" in args,timing)
            self.assertIn("reusepresent",args)
            for flag in ("streamhints","parallelbc7","workercost","fullhd","presentprobe"):
                self.assertNotIn(flag,args)

    def test_720p_modes(self):
        for version in ("0.20.33","0.20.34","0.20.35","0.20.37","0.20.38","0.20.39","0.20.40","0.20.41","0.20.42","0.20.43","0.20.44"):
            for mode in ("reuse","diagnose","compare"):
                with self.subTest(version=version,mode=mode):
                    calls=self.launch(mode,["showing=false","versionName="+version,"","Status: ok","2345"])
                    args=calls[3].args
                    self.assertEqual(args[:6],("shell","am","start","-W","-n",poco_reuse.PACKAGE+"/.MainActivity"))
                    self.assertNotIn("fullhd",args)
                    self.assertNotIn("nativejobs",args)
                    self.assertNotIn("pool8",args)
                    self.assertNotIn("workercost",args)
                    self.assertNotIn("parallelbc7",args)
                    self.assertNotIn("samplecpu",args)
                    self.assertEqual("presentprobe" in args,mode=="diagnose")
                    self.assertEqual("presentbench" in args,mode=="compare")
                    self.assertEqual("reusepresent" in args,mode!="compare")

    def test_stream_hints_require_v50(self):
        from poco_split_run import check_context
        for release,mode in ((49,"logicrenderplay"),(50,"logicwideplay"),(50,"logicrenderplay")):
            phone=Mock(side_effect=["showing=false",f"versionName=0.20.{release}","","Status: ok","2345"])
            def launch():poco_reuse.start(mode,connected=(phone,{"model":"2311DRK48I"}),stream_hints=True)
            if release==49 or "wide" in mode:
                with self.assertRaises(SystemExit):launch()
                self.assertEqual(phone.call_count,3)
            else:
                launch()
                self.assertIn("streamhints",phone.call_args_list[3].args)
        log="12-17 15:00:01.100 111 222 I OriNative: GuestLocal direct=1 stream=1 ready=1 timing=0\n"
        check_context(log,111,222,False,True)
        for bad in ("",log+log,log.replace("ready=1","ready=0"),log.replace("222","333")):
            with self.assertRaises(ValueError):check_context(bad,111,222,False,True)

    def test_native_426_modes(self):
        for mode in ("logicnative","logicnativecost","logicnativeplay"):
            with self.assertRaises(SystemExit):
                self.launch(mode,["showing=false","versionName=0.20.50",""])
            args=self.launch(mode,["showing=false","versionName=0.20.51","","Status: ok","2345"])[3].args
            self.assertEqual(args[args.index("nativejobs")+1],mode.removesuffix("cost"))
            self.assertEqual("workercost" in args,mode.endswith("cost"))

    def test_049_render_modes(self):
        for mode in ("logicrender","logicrenderplay","logicrendercost","logiclanes","logiclanescost"):
            with self.assertRaises(SystemExit):
                self.launch(mode,["showing=false","versionName=0.20.48",""])
            args=self.launch(mode,["showing=false","versionName=0.20.49","","Status: ok","2345"])[3].args
            self.assertEqual(args[args.index("nativejobs")+1],mode.removesuffix("cost"))
            self.assertEqual("workercost" in args,mode.endswith("cost"))
            self.assertIn("reusepresent",args)

    def test_048_wide_modes(self):
        for mode in ("logicwide", "logicwideplay", "logicwidecost"):
            with self.assertRaises(SystemExit):
                self.launch(mode,["showing=false","versionName=0.20.47",""])
            args=self.launch(mode,["showing=false","versionName=0.20.48","","Status: ok","2345"])[3].args
            self.assertEqual(args[args.index("nativejobs")+1],mode.removesuffix("cost"))
            self.assertEqual("workercost" in args,mode.endswith("cost"))
            self.assertIn("reusepresent",args)
            for flag in ("samplecpu","fullhd","presentprobe","pool8"):
                self.assertNotIn(flag,args)

    def test_047_main_modes(self):
        for mode in ("logicmain", "logicmainplay", "logicmaincost"):
            with self.assertRaises(SystemExit):
                self.launch(mode,["showing=false","versionName=0.20.46",""])
            args=self.launch(mode,["showing=false","versionName=0.20.47","","Status: ok","2345"])[3].args
            self.assertEqual(args[args.index("nativejobs")+1],mode.removesuffix("cost"))
            self.assertEqual("workercost" in args,mode.endswith("cost"))
            self.assertIn("reusepresent",args)
            for flag in ("samplecpu","fullhd","presentprobe","pool8"):
                self.assertNotIn(flag,args)

    def test_workers_are_opt_in(self):
        with self.assertRaises(SystemExit):
            self.launch("workers",["showing=false","versionName=0.20.35",""])
        args=self.launch("workers",["showing=false","versionName=0.20.38","","Status: ok","2345"])[3].args
        self.assertIn("workercost",args)
        self.assertIn("reusepresent",args)
        for option in ("presentbench","presentprobe","pool8","fullhd","samplecpu","parallelbc7"):
            self.assertNotIn(option,args)

    def test_isolate_main_pair(self):
        for mode in ("logicpair","logicpaircost","logicblock","logicblockcost","logicscan","logicscancost"):
            with self.assertRaises(SystemExit):
                self.launch(mode,["showing=false","versionName=0.20.45",""])
            args=self.launch(mode,["showing=false","versionName=0.20.46","","Status: ok","2345"])[3].args
            self.assertIn(mode.removesuffix("cost"),args)
            self.assertIn("reusepresent",args)
            self.assertEqual("workercost" in args,mode.endswith("cost"))
            for flag in ("fullhd","samplecpu","logic610","parallelbc7","presentprobe"):
                self.assertNotIn(flag,args)

    def test_preparation_requires_45(self):
        for mode in ("logic610","logic610cost"):
            with self.assertRaises(SystemExit):
                self.launch(mode,["showing=false","versionName=0.20.44",""])
            args=self.launch(mode,["showing=false","versionName=0.20.45","","Status: ok","2345"])[3].args
            self.assertIn("reusepresent",args)
            self.assertIn("logic610",args)
            self.assertEqual("workercost" in args,mode.endswith("cost"))
            self.assertNotIn("fullhd",args)

    def test_cpu_profile_is_isolated(self):
        with self.assertRaises(SystemExit):
            self.launch("profile",["showing=false","versionName=0.20.38",""])
        with self.assertRaises(SystemExit):
            self.launch("profile",["showing=false","versionName=0.20.39",""])
        args=self.launch("profile",["showing=false","versionName=0.20.40","","Status: ok","2345"])[3].args
        self.assertIn("samplecpu",args)
        self.assertIn("reusepresent",args)
        for opt in ("parallelbc7","workercost","fullhd","presentbench","presentprobe"):
            self.assertNotIn(opt,args)

    def test_jobs_are_independent(self):
        for mode,value in [("scheduler","copy"),("pooltextures","textures")]:
            with self.assertRaises(SystemExit):
                self.launch(mode,["showing=false","versionName=0.20.40",""])
            args=self.launch(mode,["showing=false","versionName=0.20.41","","Status: ok","2345"])[3].args
            self.assertEqual(args[-3:],("--es","nativejobs",value))
            self.assertIn("reusepresent",args)
            for option in ("parallelbc7","workercost","samplecpu","fullhd","presentbench","presentprobe"):
                self.assertNotIn(option,args)

    def test_dual_is_isolated(self):
        with self.assertRaises(SystemExit):
            self.launch("dual",["showing=false","versionName=0.20.41",""])
        args=self.launch("dual",["showing=false","versionName=0.20.42","","Status: ok","2345"])[3].args
        self.assertEqual(args[-3:],("--es","nativejobs","dual"))
        self.assertIn("reusepresent",args)
        for key in ("fullhd","workercost","parallelbc7","samplecpu","presentprobe","presentbench"):
            self.assertNotIn(key,args)

    def test_split_requires_44_and_no_other_trials(self):
        for mode in ("split","splitorder","splitcost"):
            with self.assertRaises(SystemExit):
                self.launch(mode,["showing=false","versionName=0.20.43",""])
            args=self.launch(mode,["showing=false","versionName=0.20.44","","Status: ok","2345"])[3].args
            self.assertEqual(args[-3:],("--es","nativejobs",mode))
            self.assertIn("reusepresent",args)
            for flag in ("samplecpu","workercost","dual","fullhd","presentprobe","presentbench"):
                self.assertNotIn(flag,args)

    def test_logic_is_isolated(self):
        for unit in ("logic330","logic426"):
            for suffix in ("","cost"):
                with self.assertRaises(SystemExit):
                    self.launch(unit+suffix,["showing=false","versionName=0.20.42",""])
                args=self.launch(unit+suffix,["showing=false","versionName=0.20.43","","Status: ok","2345"])[3].args
                self.assertIn("reusepresent",args)
                self.assertEqual(args[args.index("nativejobs")+1],unit)
                self.assertEqual("workercost" in args,bool(suffix))
                for flag in ("fullhd","presentbench","presentprobe","samplecpu","parallelbc7","dual"):
                    self.assertNotIn(flag,args)

    def test_textures_are_isolated(self):
        args=self.launch("textures",["showing=false","versionName=0.20.38","","Status: ok","2345"])[3].args
        self.assertIn("parallelbc7",args)
        self.assertIn("reusepresent",args)
        self.assertNotIn("workercost",args)
        self.assertNotIn("fullhd",args)

    def test_preserves_running_process(self):
        with self.assertRaisesRegex(SystemExit,"preservada"):
            self.launch("reuse",["showing=false","versionName=0.20.35","2345"])

    def test_locked_or_unrecognized(self):
        for answers in (["showing=true"],["showing=false","versionName=0.20.32"],["showing=false","versionName=0.20.36"]):
            with self.assertRaises(SystemExit):
                self.launch("compare",answers)


if __name__=="__main__":
    unittest.main()
