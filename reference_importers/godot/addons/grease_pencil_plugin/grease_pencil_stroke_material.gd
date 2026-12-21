@tool
class_name GreasePencilStrokeMaterial
extends ShaderMaterial

const STROKE_SHADER :Shader = preload("res://addons/grease_pencil_plugin/grease_pencil_stroke_shader.gdshader")

enum StrokeType { 
	Line = 0,
	Dots = 1,
	Squares = 2
}

enum StrokeStyle {
	Solid = 0,
	Texture = 1
}

enum StrokePlacement {
	Count = 0,
	Radius = 1,
	Density = 2
}

enum StrokeAlignment {
	Path = 0,
	Object = 1,
	Fixed = 2
}

func ensure_shader():	
	if shader != STROKE_SHADER:
		shader = STROKE_SHADER	

@export var stroke_type: StrokeType = StrokeType.Line :
		get:
			ensure_shader()
			return self.get_shader_parameter("stroke_type")
		set(value):
			ensure_shader()
			self.set_shader_parameter("stroke_type", value as int)			
			notify_property_list_changed()
			
@export var stroke_style: StrokeStyle = StrokeStyle.Solid :
		get:
			ensure_shader()
			return self.get_shader_parameter("stroke_style")
		set(value):
			ensure_shader()
			self.set_shader_parameter("stroke_style", value as int)
			notify_property_list_changed()

var stroke_texture: Texture2D:
	get:
		ensure_shader()
		return self.get_shader_parameter("stroke_texture")
	set(value):
		ensure_shader()
		self.set_shader_parameter("stroke_texture", value)

var stroke_placement: StrokePlacement = StrokePlacement.Radius :
		get:
			ensure_shader()
			return self.get_shader_parameter("stroke_placement")
		set(value):
			ensure_shader()
			self.set_shader_parameter("stroke_placement", value as int)
			notify_property_list_changed()

var stroke_spacing: float = 1.0 :
		get:
			ensure_shader()
			return self.get_shader_parameter("stroke_spacing")
		set(value):
			ensure_shader()
			self.set_shader_parameter("stroke_spacing", value)
			
var stroke_count: int = 1.0 :
		get:
			ensure_shader()
			return self.get_shader_parameter("stroke_count")
		set(value):
			ensure_shader()
			self.set_shader_parameter("stroke_count", value as int)

var stroke_density: float = 1.0 :
		get:
			ensure_shader()
			return self.get_shader_parameter("stroke_density")
		set(value):
			ensure_shader()
			self.set_shader_parameter("stroke_density", value)

var base_color: Color:
		get:
			ensure_shader()
			return self.get_shader_parameter("base_color")			
		set(color):
			ensure_shader()			
			self.set_shader_parameter("base_color", color)
			
var stroke_blend: float = 1 :
		get:
			ensure_shader()
			return self.get_shader_parameter("stroke_blend")			
		set(value):
			ensure_shader()
			self.set_shader_parameter("stroke_blend", value)

var stroke_alignment: StrokeAlignment = StrokeAlignment.Path :
		get:
			ensure_shader()
			return self.get_shader_parameter("stroke_alignment")			
		set(value):
			ensure_shader()
			self.set_shader_parameter("stroke_alignment", value)
			notify_property_list_changed()
			
var stroke_rotation: float = 0. :
		get:
			ensure_shader()
			return self.get_shader_parameter("stroke_rotation")			
		set(value):
			ensure_shader()
			self.set_shader_parameter("stroke_rotation", value)

var stroke_uv_factor: float = 100. :
		get:
			ensure_shader()
			return self.get_shader_parameter("stroke_uv_factor")			
		set(value):
			ensure_shader()
			self.set_shader_parameter("stroke_uv_factor", value)

var randomize_noise: Texture2D :
		get:
			ensure_shader()
			return self.get_shader_parameter("noise")			
		set(value):
			ensure_shader()
			self.set_shader_parameter("noise", value)

var randomize_noise_scale: float = 0. :
		get:
			ensure_shader()
			return self.get_shader_parameter("randomize_noise_scale")			
		set(value):
			ensure_shader()
			self.set_shader_parameter("randomize_noise_scale", value)

var randomize_frame_rate: float = 6. :
		get:
			ensure_shader()
			return self.get_shader_parameter("randomize_frame_rate")			
		set(value):
			ensure_shader()
			self.set_shader_parameter("randomize_frame_rate", value)

var randomize_boil_strength: float = 0. :
		get:
			ensure_shader()
			return self.get_shader_parameter("boil_strength")			
		set(value):
			ensure_shader()
			self.set_shader_parameter("boil_strength", value)

var randomize_size: float = 0. :
		get:
			ensure_shader()
			return self.get_shader_parameter("randomize_size")			
		set(value):
			ensure_shader()
			self.set_shader_parameter("randomize_size", value)

var randomize_strength: float = 0. :
		get:
			ensure_shader()
			return self.get_shader_parameter("randomize_strength")			
		set(value):
			ensure_shader()
			self.set_shader_parameter("randomize_strength", value)

var randomize_rotation: float = 0. :
		get:
			ensure_shader()
			return self.get_shader_parameter("randomize_rotation")			
		set(value):
			ensure_shader()
			self.set_shader_parameter("randomize_rotation", value)

var randomize_hue: float = 0. :
		get:
			ensure_shader()
			return self.get_shader_parameter("randomize_hue")			
		set(value):
			ensure_shader()
			self.set_shader_parameter("randomize_hue", value)

var randomize_saturation: float = 0. :
		get:
			ensure_shader()
			return self.get_shader_parameter("randomize_saturation")			
		set(value):
			ensure_shader()
			self.set_shader_parameter("randomize_saturation", value)

var randomize_value: float = 0. :
		get:
			ensure_shader()
			return self.get_shader_parameter("randomize_value")			
		set(value):
			ensure_shader()
			self.set_shader_parameter("randomize_value", value)



var performance_max_adjacent_strokes: int = 8. :
		get:
			ensure_shader()
			return self.get_shader_parameter("performance_max_adjacent_strokes")			
		set(value):
			ensure_shader()
			self.set_shader_parameter("performance_max_adjacent_strokes", value)




## .. And the Main Event! This func refers to the vars above.
func _get_property_list():
	if Engine.is_editor_hint(): # Use this if you make a @tool.
		var ret: Array[Dictionary] = []
		var is_line = self.stroke_type == StrokeType.Line
		if !is_line:	
			ret.append({
			  "name": &"stroke_placement", # Note the g0_ here. It's ugly, but meh.
			  "type": TYPE_INT,
			  "usage": PROPERTY_USAGE_DEFAULT,
			  "hint": PROPERTY_HINT_ENUM,
			  "hint_string": ",".join(StrokePlacement.keys())
	 	  	})
			if self.stroke_placement == StrokePlacement.Count:
				ret.append({
					"name": &"stroke_count",
					"type": TYPE_INT,
					"usage": PROPERTY_USAGE_DEFAULT,
					"hint_string": "1,100, or_greater", # See docs!
					"hint": PROPERTY_HINT_RANGE
				 })
			elif self.stroke_placement == StrokePlacement.Radius:
				ret.append({
					"name": &"stroke_spacing",
					"type": TYPE_FLOAT,
					"usage": PROPERTY_USAGE_DEFAULT,
					"hint_string": "0,2, or_greater", # See docs!
					"hint": PROPERTY_HINT_RANGE
				 })
			elif self.stroke_placement == StrokePlacement.Density:
				ret.append({
					"name": &"stroke_density",
					"type": TYPE_FLOAT,
					"usage": PROPERTY_USAGE_DEFAULT					
				 })
		if self.stroke_style == StrokeStyle.Texture:
			ret.append({
				"name": &"stroke_texture",
				"type": TYPE_OBJECT,
				"usage": PROPERTY_USAGE_DEFAULT
			 })
		ret.append({
			"name": &"base_color",
			"type": TYPE_COLOR,
			"usage": PROPERTY_USAGE_DEFAULT
		 })
		if self.stroke_style == StrokeStyle.Texture:
			ret.append({
				"name": &"stroke_blend",
				"type": TYPE_FLOAT,
				"usage": PROPERTY_USAGE_DEFAULT,
				"hint_string": "0,1",
				"hint": PROPERTY_HINT_RANGE
			 })
		if self.stroke_type == StrokeType.Line && self.stroke_style == StrokeStyle.Texture:
			ret.append({
				"name": &"stroke_uv_factor",
				"type": TYPE_FLOAT,
				"usage": PROPERTY_USAGE_DEFAULT
			 })			
		if self.stroke_type == StrokeType.Dots || self.stroke_type == StrokeType.Squares:
			ret.append({
				"name": &"stroke_alignment",
				"type": TYPE_INT,
 				"hint":PROPERTY_HINT_ENUM,
			  	"hint_string": ",".join(StrokeAlignment.keys())
			})
			ret.append({
				"name": &"stroke_rotation",
				"type": TYPE_FLOAT,
				"usage": PROPERTY_USAGE_DEFAULT,
				"hint_string": "-90,90",
				"hint": PROPERTY_HINT_RANGE
			 })
		# This is how you make a GROUP using PREFIXES
		ret.append({
			"name": &"Randomize",
			"type": TYPE_NIL,
			"usage": PROPERTY_USAGE_GROUP,
			"hint_string" : &"randomize_" # members must start with randomize_
		 })
		
		ret.append({
			"name": &"randomize_noise",
			"type": TYPE_OBJECT,
			"usage": PROPERTY_USAGE_DEFAULT
		})
		ret.append({
			"name": &"randomize_noise_scale",
			"type": TYPE_FLOAT,
			"usage": PROPERTY_USAGE_DEFAULT,			
		})
		ret.append({
			"name": &"randomize_frame_rate",
			"type": TYPE_FLOAT,
			"usage": PROPERTY_USAGE_DEFAULT,
			"hint_string": "0,60, or_greater",
			"hint": PROPERTY_HINT_RANGE			
		})
		ret.append({
			"name": &"randomize_boil_strength",
			"type": TYPE_FLOAT,
			"usage": PROPERTY_USAGE_DEFAULT,
			"hint_string": "0,1, or_greater",
			"hint": PROPERTY_HINT_RANGE
		})
		
		ret.append({
			"name": &"randomize_size",
			"type": TYPE_FLOAT,
			"usage": PROPERTY_USAGE_DEFAULT,
			"hint_string": "0,1, or_greater",
			"hint": PROPERTY_HINT_RANGE
		})
		
		ret.append({
			"name": &"randomize_strength",
			"type": TYPE_FLOAT,
			"usage": PROPERTY_USAGE_DEFAULT,
			"hint_string": "0,1, or_greater",
			"hint": PROPERTY_HINT_RANGE
		})
		
		ret.append({
			"name": &"randomize_rotation",
			"type": TYPE_FLOAT,
			"usage": PROPERTY_USAGE_DEFAULT,
			"hint_string": "0,1, or_greater",
			"hint": PROPERTY_HINT_RANGE
		})
		
		ret.append({
			"name": &"randomize_hue",
			"type": TYPE_FLOAT,
			"usage": PROPERTY_USAGE_DEFAULT,
			"hint_string": "0,1, or_greater",
			"hint": PROPERTY_HINT_RANGE
		})
		
		ret.append({
			"name": &"randomize_saturation",
			"type": TYPE_FLOAT,
			"usage": PROPERTY_USAGE_DEFAULT,
			"hint_string": "0,1, or_greater",
			"hint": PROPERTY_HINT_RANGE
		})
		
		ret.append({
			"name": &"randomize_value",
			"type": TYPE_FLOAT,
			"usage": PROPERTY_USAGE_DEFAULT,
			"hint_string": "0,1, or_greater",
			"hint": PROPERTY_HINT_RANGE
		})		
		
		# This is how you make a GROUP using PREFIXES
		ret.append({
			"name": &"Performance",
			"type": TYPE_NIL,
			"usage": PROPERTY_USAGE_GROUP,
			"hint_string" : &"performance_" # members must start with randomize_
		 })
		
		ret.append({
			"name": &"performance_max_adjacent_strokes",
			"type": TYPE_INT,
			"usage": PROPERTY_USAGE_DEFAULT,
			"hint_string": "0, 16, or_greater",
			"hint": PROPERTY_HINT_RANGE
		})
		return ret
	return []
	
func _init() -> void:	
	self.ensure_shader()	

# Called when the node enters the scene tree for the first time.
func _ready() -> void:
	self.ensure_shader()
