from pathlib import Path
import unittest
import struct

class IconTests(unittest.TestCase):
    def test_windows_resolutions(self):
        root = Path(__file__).resolve().parents[1]/"rmg_desktop"
        data = (root/"rmg.ico").read_bytes()
        self.assertEqual(struct.unpack_from("<HHH",data),(0,1,9))
        sizes = set()
        for i in range(9):
            w,h,depth,n,offset = struct.unpack_from("<BB4xHII",data,6+16*i)
            self.assertEqual(w,h)
            self.assertEqual(depth,32)
            self.assertEqual(len(data[offset:offset+n]),n)
            sizes.add(w or 256)
        self.assertEqual(sizes,{16,20,24,32,40,48,64,128,256})
        self.assertEqual(struct.unpack_from(">II",(root/"mark.png").read_bytes(),16),(40,40))
