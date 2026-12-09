"""Opt in with GATEWAY_TEST_VISION=1 after downloading yolo11s.pt. No webcam."""
import os
from pathlib import Path
import tempfile
import time
import unittest
from gateway.config import Vision
from gateway.engine import Gateway
from gateway.infrastructure.yolo_vision import VisionWorker


@unittest.skipUnless(os.environ.get('GATEWAY_TEST_VISION')=='1', 'Optional real YOLO video test')
class VisionTest(unittest.TestCase):
    def test_capture_inference_jpeg_and_shutdown(self):
        import cv2
        import numpy as np
        weights=Path(__file__).resolve().parents[1]/'yolo11s.pt'
        self.assertTrue(weights.is_file(), 'Download the model before this opt-in test')
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'test.avi'
            writer=cv2.VideoWriter(str(path),cv2.VideoWriter_fourcc(*'MJPG'),5,(640,480))
            self.assertTrue(writer.isOpened())
            for _ in range(50): writer.write(np.zeros((480,640,3),dtype=np.uint8))
            writer.release()
            gateway=Gateway(lambda *a:None,lambda *a:None)
            worker=VisionWorker(Vision(video_source=str(path),model=str(weights),loop_video=False),gateway)
            try:
                worker.start()
                deadline=time.monotonic()+20
                while time.monotonic()<deadline and not gateway.jpeg:
                    time.sleep(.1)
                self.assertIsNotNone(gateway.jpeg)
                self.assertEqual(gateway.vision_count,0)
                self.assertTrue(gateway.state()['vision']['frame_fresh'])
                self.assertIsNotNone(cv2.imdecode(np.frombuffer(gateway.jpeg,dtype=np.uint8),cv2.IMREAD_COLOR))
            finally:
                worker.stop()
            self.assertFalse(any(t.is_alive() for t in worker.threads))


if __name__=='__main__': unittest.main()
