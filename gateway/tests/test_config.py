import tempfile
from pathlib import Path
import unittest
from pydantic import ValidationError
from gateway.config import Settings, load_config


class ConfigTest(unittest.TestCase):
    def test_lan_requires_password_and_cloud_requires_token(self):
        for values in ({"web":{"host":"0.0.0.0"}}, {"coreiot":{"enabled":True}},
                       {"vision":{"enabled":True,"simulation":True}}):
            with self.assertRaises(ValidationError): Settings(**values)
        config=Settings(web={"host":"0.0.0.0","password":"strong-password"})
        self.assertFalse(config.coreiot.enabled)

    def test_paths_resolve_relative_to_config(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'config.yaml'
            path.write_text('vision:\n  video_source: samples/test.mp4\n  model: yolo11s.pt\nstorage:\n  directory: data\n')
            config=load_config(path)
            self.assertEqual(config.vision.video_source,str(Path(directory)/'samples/test.mp4'))
            self.assertEqual(config.storage.directory,str(Path(directory)/'data'))
            self.assertEqual(config.vision.model,str(Path(directory)/'yolo11s.pt'))


if __name__=='__main__': unittest.main()
