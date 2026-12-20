import os
import shutil
import bpy
from bpy.app.handlers import persistent


def _get_data_dir():
    data_dir = bpy.utils.extension_path_user(
        __package__, path="blend/1_0_0", create=True  # type: ignore
    )
    return data_dir


def get_path(library_name="GreasePencilExporter.blend"):
    data_dir = _get_data_dir()
    path = os.path.join(data_dir, library_name)
    return path


def load(library_name="GreasePencilExporter.blend"):
    path = get_path(library_name=library_name)
    return bpy.data.libraries.load(path, link=True)


def _create_or_update_linked_lib_impl(library_name="GreasePencilExporter.blend"):
    data_dir = _get_data_dir()
    location = os.path.join(data_dir, library_name)
    shutil.copy2(
        os.path.join(os.path.dirname(__file__), library_name),
        location,
    )
    if library_name in bpy.data.libraries:
        lib = bpy.data.libraries[library_name]
        lib.filepath = location
        lib.reload()


def _find_node_tree(group_name, library_name="GreasePencilExporter.blend"):
    for node_group in bpy.data.node_groups:
        if (
            node_group.name == group_name
            and node_group.library is not None
            and node_group.library.name == library_name
        ):
            return node_group
    return None


def load_grease_pencil_to_mesh_node_tree(
    library_name="GreasePencilExporter.blend",
) -> bpy.types.NodeTree | None:
    group_name = "Grease Pencil to Mesh"
    found_group = _find_node_tree(group_name, library_name)
    if found_group is None:
        with load(library_name=library_name) as (_, data_to):  # type: ignore
            data_to.node_groups.append(group_name)
        return _find_node_tree(group_name, library_name)
    else:
        return found_group


@persistent
def create_or_update_linked_lib(_):
    _create_or_update_linked_lib_impl()
    load_grease_pencil_to_mesh_node_tree()
