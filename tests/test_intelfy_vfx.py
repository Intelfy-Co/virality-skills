"""Offline checks, no production credentials or Roblox requests."""
import hashlib,io,json,os,sys,tempfile,unittest,urllib.error
from contextlib import redirect_stdout
from unittest.mock import patch
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'skills/intelfy-vfx/scripts'))
import upload_image,vfx

class ClientTest(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.out=Path(t.name)
        self.png=b'\x89PNG\r\n\x1a\n'+b'\0'*8+b'\0\0\x04\0'*2
        path='/api/vfx/v1/effects/4709/files/flipbook'
        self.row={'id':4709,'name':'Frost','usage':'Punch.','assets':{'flipbook':{'url':path,'filename':'4709-test.png','sha256':hashlib.sha256(self.png).hexdigest()}}}
    def test_integrity(self):
        with patch.object(vfx,'detail',return_value=self.row),patch.object(vfx,'request',return_value=self.png+b'.'):
            with self.assertRaisesRegex(ValueError,'SHA-256'):vfx.fetch(4709,self.out,['flipbook'])
        self.assertEqual(list(self.out.iterdir()),[])
        self.row['assets']['flipbook']['url']='https://example.org/files'
        with patch.object(vfx,'detail',return_value=self.row):
            with self.assertRaisesRegex(ValueError,'Unexpected'):vfx.fetch(4709,self.out,['flipbook'])
    def test_explicit_image_upload(self):
        with patch.object(vfx,'detail',return_value=self.row),patch.object(vfx,'request',return_value=self.png),patch.dict(os.environ,ROBLOX_OPEN_CLOUD_API_KEY='local-test-only'):
            with patch.object(upload_image,'cloud',side_effect=[{'path':'operations/test-id'},{'done':True,'response':{'assetType':'Image','assetId':'7654321'}}]) as cloud:
                for _ in range(2):
                    reply=upload_image.publish(4709,self.out,'groupId','123456')
                    self.assertEqual(reply['imageId'],'7654321')
                self.assertEqual(cloud.call_count,2)
                create,poll=cloud.call_args_list
                self.assertIn(b'"assetType": "Image"',create.args[1])
                self.assertIn(b'"groupId": "123456"',create.args[1])
                self.assertIn(self.png,create.args[1])
                self.assertEqual(poll.args[0],'operations/test-id')
    def test_native_model_and_remake(self):
        for i,model in [(7151,'WildlightFX'),(4757,'ReliefFX')]:
            with self.subTest(i=i):
                self.assertEqual(vfx.number(str(i)),i)
                data=b'local model test'
                entry={'url':f'/api/vfx/v1/effects/{i}/files/model','filename':model+'.rbxm','sha256':hashlib.sha256(data).hexdigest()}
                assets={'model':entry}
                if i==4757:assets['flipbook']={}
                with patch.object(vfx,'detail',return_value={'id':i,'assets':assets}),patch.object(vfx,'request',return_value=data):
                    _,files=vfx.fetch(i,self.out/str(i),['model'])
                    self.assertEqual(files['model'].read_bytes(),data)
                    if i==7151:
                        with self.assertRaisesRegex(ValueError,'Native 3D'):vfx.fetch(i,self.out,['flipbook'])
                    entry['filename']='unexpected.luau'
                    with self.assertRaisesRegex(ValueError,'Unexpected'):vfx.fetch(i,self.out,['model'])

    def test_individual_model(self):
        data=b'packaged tracks'
        entry={'url':'/api/vfx/v1/effects/41/files/model','filename':'Relief41.rbxm','sha256':hashlib.sha256(data).hexdigest()}
        row={'id':41,'assets':{'flipbook':{},'model':entry},'native3d':{'module':'Relief41','preset':41}}
        with patch.object(vfx,'detail',return_value=row),patch.object(vfx,'request',return_value=data):
            _,files=vfx.fetch(41,self.out,['model'])
            self.assertEqual(files['model'].read_bytes(),data)
            entry['filename']='Relief42.rbxm'
            with self.assertRaisesRegex(ValueError,'filename'):vfx.fetch(41,self.out,['model'])
            entry['filename']='Relief41.rbxm'
            row['native3d']['preset']=42
            with self.assertRaisesRegex(ValueError,'binding'):vfx.fetch(41,self.out,['model'])

    def test_wrong_id(self):
        with self.assertRaises(ValueError):vfx.install(4709,self.out,self.out,'4709')


    def test_versioned_search_and_context(self):
        root = Path(__file__).resolve().parents[1]
        version = json.loads((root / ".claude-plugin/plugin.json").read_text())["version"]
        self.assertEqual(vfx.VERSION.read_text().strip(), version)
        for toggle, query, expected in [("1", "glowing ice punch", "punch"),
                                        ("1", "custom effect", None), ("0", "frost punch", None)]:
            with self.subTest(query=query, toggle=toggle), patch.dict(os.environ, INTELFY_VFX_SEARCH_CONTEXT=toggle), \
                    patch.object(vfx.opener, "open") as op, redirect_stdout(io.StringIO()), \
                    patch.object(sys, "argv", ["vfx.py", "search", query, "--offset", "3"]):
                response = op.return_value.__enter__.return_value
                response.read.return_value = b'{"results":[]}'
                response.status = 200
                vfx.main()
                op.assert_called_once()
                req = op.call_args.args[0]
                self.assertEqual(req.get_header("User-agent"), "Intelfy-VFX/" + version)
                self.assertEqual(req.get_header("X-intelfy-vfx-category"), expected)
                self.assertNotIn("Authorization", req.headers)
                self.assertEqual(req.full_url.split("?")[0], "https://naagstudio.com/api/vfx/v1/search")
                self.assertEqual(urllib.parse.parse_qs(urllib.parse.urlsplit(req.full_url).query),
                                 {"q":[query], "limit":["5"], "offset":["3"]})

    def test_context_is_omitted_for_files_and_unknown_categories(self):
        with patch.object(vfx.opener, "open") as op:
            op.return_value.__enter__.return_value.status = 200
            op.return_value.__enter__.return_value.read.return_value = b'{}'
            vfx.request(vfx.PREFIX+"/effects/4709", category="punch")
            vfx.request(vfx.PREFIX+"/search?q=ice", category="private game title")
            for call in op.call_args_list:
                req = call.args[0]
                self.assertEqual(set(req.headers), {"User-agent"})

    def test_throttling_reports_retry_after_without_retry(self):
        error = urllib.error.HTTPError(vfx.BASE, 429, "Too many requests", {"Retry-After":"27"}, None)
        with patch.object(vfx.opener, "open", side_effect=error) as op:
            with self.assertRaisesRegex(ValueError, "Wait 27 seconds"):
                vfx.request(vfx.PREFIX+"/facets")
            op.assert_called_once()

    def test_install_reuses_checked_cache_and_leaves_local_edits(self):
        runtime = b'return {}'
        self.row.update(continuous=False, runtime={"FieldFX.luau":{
            "url":vfx.PREFIX+"/runtime/FieldFX.luau", "filename":"FieldFX.luau",
            "sha256":hashlib.sha256(runtime).hexdigest()}})
        cache,game=self.out/"cache",self.out/"game"
        with patch.object(vfx,'detail',return_value=self.row), \
                patch.object(vfx,'request',side_effect=[self.png,runtime]) as req:
            vfx.fetch(4709,cache,['flipbook','luau'])
            result = vfx.install(4709,cache,game,'rbxassetid://7654321')
            self.assertEqual(Path(result["runtime"]).read_bytes(),runtime)
            module=Path(result["module"])
            self.assertIn('image = "7654321"',module.read_text())
            self.assertNotIn("function effect.loop",module.read_text())
            module.write_text("local changes")
            with self.assertRaisesRegex(ValueError, "Refusing to replace"):
                vfx.install(4709,cache,game,'7654321')
            self.assertEqual(module.read_text(),"local changes")
            self.assertEqual(req.call_count,2)

if __name__=='__main__':unittest.main()
