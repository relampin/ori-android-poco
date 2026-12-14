"""Exercise mesh audit behavior without game data or external files."""
from types import SimpleNamespace as Node
from unittest.mock import patch
import unittest
import struct
import audit_mesh_streams as audit


def obj(kind, value):
    def read():
        if isinstance(value, Exception):
            raise value
        return value
    return Node(type=Node(name=kind), read=read, version='unknown')


class MeshTests(unittest.TestCase):
    def scan(self, stream):
        src = Node(externals=[], objects={
            1: obj("Mesh", Node(m_StreamData=stream)),
            2: obj("SkinnedMeshRenderer", Node(m_Mesh=Node(m_FileID=0, m_PathID=1))),
            3: obj("SkinnedMeshRenderer", EOFError()),
            4: obj("Mesh", Node(m_StreamData=None)),
        })
        refs = [("test.assets", i) for i in src.objects]
        with patch.object(audit, "references", return_value=refs), \
             patch.object(audit, "serialized", return_value=src), \
             patch.object(audit, "PARTS", {"test.assets": None}), \
             patch.object(audit, "SUPPLIED", {}):
            return audit.inspect_meshes([296, 288])

    def test_missing_and_embedded(self):
        name = "sharedassets9001.assets.resS"
        rows, streams = self.scan(Node(path=name, offset=5, size=20))
        for row in rows.values():
            self.assertEqual((row["meshes"], row["external"], row["unresolved"]), (2, 1, 1))
            self.assertEqual(row["missing"], {name: 1})
            self.assertEqual(row["missing_skinned"], {name: 1})
        self.assertEqual(streams[name], dict(distinct_meshes=1, supplied=False, bytes=20, extent=25))
        log = f"stat {name}\nopen sharedassets9002.assets.resS"
        self.assertEqual(audit.match_requests(rows, log)["only_preload"], [name])
        installed = {"sharedassets9002.assets.ress"}
        self.assertFalse(audit.match_requests(rows, log, installed)["other_requests"])
        self.assertEqual(audit.match_requests(rows, "open level70", set())["other_requests"], ["level70"])
        self.assertEqual(audit.match_requests(rows, log + f"\nopen {name}")["matches"], [name])

    def test_extended_renderer(self):
        data = bytearray(192)
        struct.pack_into("<iq", data, 0, 0, 1)
        struct.pack_into("<iq", data, 132, 0, 2)
        src = Node(objects={1: obj("GameObject", None), 2: obj("Mesh", None)}, externals=[])
        reader = Node(version="2018.4f1", get_raw_data=lambda: data)
        self.assertEqual(audit.renderer_pointer(reader, src), (0, 2))
        for pos, value in ((72, -1), (144, 100000), (148, 2), (136, 1), (188, 9)):
            struct.pack_into("<i", data, pos, value)
            with self.assertRaises(ValueError):
                audit.renderer_pointer(reader, src)
            struct.pack_into("<i", data, pos, 2 if pos == 136 else 0)
        data.append(0)
        with self.assertRaises(ValueError):
            audit.renderer_pointer(reader, src)

    def test_bad_mesh_range(self):
        with self.assertRaises(ValueError):
            self.scan(Node(path="invalid.resS", offset=-1, size=2))


if __name__ == "__main__":
    unittest.main()
