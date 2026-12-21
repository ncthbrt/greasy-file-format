# This program is free software; you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation; either version 3 of the License, or
# (at your option) any later version.
#
# This program is distributed in the hope that it will be useful, but
# WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTIBILITY or FITNESS FOR A PARTICULAR PURPOSE. See the GNU
# General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with this program. If not, see <http://www.gnu.org/licenses/>.

from . import auto_load
from .blend_loader import create_or_update_linked_lib
import bpy
import msgpack

print(msgpack.__file__)

auto_load.init()


def register():
    auto_load.register()
    bpy.app.handlers.load_factory_startup_post.append(create_or_update_linked_lib)
    bpy.app.handlers.load_post.append(create_or_update_linked_lib)


def unregister():
    auto_load.unregister()
    if create_or_update_linked_lib in bpy.app.handlers.load_factory_startup_post:
        bpy.app.handlers.load_factory_startup_post.remove(create_or_update_linked_lib)
    if create_or_update_linked_lib in bpy.app.handlers.load_post:
        bpy.app.handlers.load_post.remove(create_or_update_linked_lib)
