shader_type spatial;
render_mode skip_vertex_transform, cull_disabled, depth_prepass_alpha;
#include "color_utils.gdshaderinc"

uniform int stroke_type: hint_enum("Line", "Dots", "Squares") = 0;
uniform int stroke_style: hint_enum("Solid", "Texture") = 0;

uniform int stroke_placement: hint_enum("Count", "Radius", "Density") = 1;
uniform float stroke_spacing = 0.1;
uniform float stroke_density = 10;
uniform int stroke_count = 1;

uniform vec4 base_color: source_color;

uniform sampler2D stroke_texture: source_color, hint_default_white, repeat_disable;
uniform float stroke_blend: hint_range(0, 1) = 1.0;
uniform int stroke_alignment: hint_enum("Path", "Object", "Fixed") = 0;
uniform float stroke_rotation: hint_range(-90.0, 90.0) = 0;
uniform float stroke_uv_factor = 1.;

group_uniforms Randomize;
uniform sampler2D noise: repeat_enable;
uniform float randomize_noise_scale = 0.0;
uniform float randomize_frame_rate = 12.0;
uniform float boil_strength = 0.0;
uniform float randomize_size = 0.0;
uniform float randomize_strength = 0.0;
uniform float randomize_rotation = 0.0;
uniform float randomize_hue = 0.0;
uniform float randomize_saturation = 0.0;
uniform float randomize_value = 0.0;

varying vec4 vertex_color;

// UV
 varying float factor;
 varying flat float signed_offset;

// UV2
varying float accumulative_length;
varying float softness;
// CUSTOM0
varying float u_scale;
varying float uv_rotation;
varying vec2 uv_translation;
// CUSTOM1
varying vec2 uv_scale;
varying float point_index;
varying float accumulative_stroke_count;
varying vec3 offset;

void vertex() {
	vec3 curve_tangent = normalize(MODELVIEW_MATRIX * vec4(NORMAL, 0.)).xyz;
	NORMAL = vec3(0, 0, -1);
	float frame_rate = randomize_frame_rate > 0. ? floor(TIME * randomize_frame_rate) / randomize_frame_rate: 0.5;	
	vec2 noise_uv = fract(vec2(randomize_noise_scale * UV.x, frame_rate));
	vec3 noise_value = texture(noise, noise_uv).rgb;
	VERTEX += boil_strength * ((noise_value.rgb - 0.5) * 2.);
	TANGENT = curve_tangent;
	vertex_color = COLOR * base_color;	
	signed_offset = UV.y * 2. - 1.;
	factor = UV.x;	
	UV = vec2(UV.x, sign(signed_offset) > 0. ? 1. : 0.);
	BINORMAL = normalize(cross(TANGENT, NORMAL));	
	BINORMAL = normalize(vec3(BINORMAL.xy, 0));
	offset = signed_offset*(inverse(MODELVIEW_MATRIX) * vec4(BINORMAL, 0)).xyz;			
	VERTEX = (MODELVIEW_MATRIX * vec4(VERTEX - offset, 1.)).xyz;
	if(stroke_type == 0) // Line
	{
		UV = vec2(stroke_uv_factor, 1) * UV;
	}
	else 
	{	
		UV = UV;		
	}
	accumulative_length = UV2.x;
	softness = UV2.x;
	
	u_scale = CUSTOM0.x;
	uv_rotation = CUSTOM0.y;
	uv_translation = vec2(CUSTOM0.zw);	
	uv_scale = vec2(CUSTOM1.xy);
	point_index = CUSTOM1.z;
	accumulative_stroke_count = CUSTOM1.w;	
}

vec2 compute_uv_rotation(vec2 uv, float rotation) {
	vec2 result = uv - 0.5;
	float cos_rot = cos(rotation + stroke_rotation / 180. * PI);
	float sin_rot = sin(rotation + stroke_rotation  / 180. * PI);
	result = vec2(result.x * cos_rot - result.y * sin_rot, result.x * sin_rot + result.y * cos_rot);
	result += 0.5;	
	return result;
}

vec2 compute_uv_translation_and_scale(vec2 uv) {
	return uv * uv_scale + uv_translation;
}

vec4 calculate_stroke(vec2 uv, float stroke_index) {
	vec4 result = vec4(0, 0, 0, 1.);
	float frame_rate = randomize_frame_rate > 0. ? floor(TIME * randomize_frame_rate) / randomize_frame_rate: 0.5;	
	vec2 noise_uv = fract(vec2(randomize_noise_scale * floor(stroke_index), frame_rate));
	vec3 noise_value = texture(noise, noise_uv).rgb;
	uv = compute_uv_rotation(uv, uv_rotation + randomize_rotation * PI * (fract(13.*noise_value.g)));
	float dist;
	float random_softness = softness + randomize_strength * fract(19.*noise_value.r);		
	if(stroke_type == 1)  // DOTS
	{
		dist = 2. * distance(uv, vec2(0.5));
		dist = dist + randomize_size * (fract(7.*noise_value.r));	
	}
	else
	{
		dist = max(abs(uv.x - 0.5), abs(uv.y - 0.5)) * 2.;
		dist = dist + randomize_size * (fract(7.*noise_value.r));	
	}
	result.a = 1. - smoothstep(1. - random_softness, 1., dist);
	if(stroke_style == 1)  // Texture
	{				
		vec2 texture_uv = compute_uv_translation_and_scale(uv);
		vec4 stroke_sample = texture(stroke_texture, fract(texture_uv));	
		result.rgb *= stroke_sample.a * stroke_sample.rgb;
		result.a *= stroke_sample.a;
	}
	return result;
}

vec3 randomize_color(vec3 color, vec2 uv) {
	vec3 noise_values = texture(noise, uv).rgb;
	vec3 hsv = get_hsv(color);
	noise_values = 2.*(noise_values - 0.5);
	hsv += vec3(randomize_hue, randomize_saturation, randomize_value) * noise_values;
	return get_rgb(hsv);
}

uniform int performance_max_adjacent_strokes = 8;

void fragment() {
	ALBEDO = vec3(0);	
	float half = abs(2. * (UV.y - 0.5));
	ALPHA = vertex_color.a;	
	EMISSION = vertex_color.rgb;
	vec4 out_color = vec4(0, 0, 0, 1.);
	if(stroke_type == 0) // Line 
	{
		out_color.a *= 1. - smoothstep(1. - softness, 1., half);
		if(stroke_style == 1) // Texture 
		{
			vec4 color = texture(stroke_texture, UV);	
			out_color *= color;			
		}
	}
	else // Squares or dots
	{
		float delta_u = 0.;
		int adjacent_strokes = performance_max_adjacent_strokes;
		vec2 uv;
		float stroke_index;
		if(stroke_placement == 0) // Count 
		{
			// This is the index of the current stroke. 
			// But if the strokes overlap, then MORE than one stroke 
			// is possible at this point. What do?
			// Calculate overlaps
			// How? Need to ALSO include length of segment			
			stroke_index = point_index * float(stroke_count);
			float stroke_frequency = float(stroke_count);
			float u = fract(stroke_index) / abs(2. * signed_offset);
			uv = vec2(u, UV.y);
			delta_u = stroke_frequency / abs(0.125 * signed_offset);
			adjacent_strokes = min(performance_max_adjacent_strokes, stroke_count);
		}
		else if(stroke_placement == 1)  // Radius
		{
			// For this one we need the total 
			// length of the stroke to get the indices of the 
			// stroke elements. Pack in UVs?
			// Above is wrong.It isn't quite correct. Because this is 
			// dependant upon the _radius_ of the preceeding
			// strokes. We need to compute the index in blender and pack in
			// CUSTOM1.w		
			float stroke_frequency = 1. / stroke_spacing;
			stroke_index = 0.125 * accumulative_stroke_count * stroke_frequency - 0.125;	
			float u = fract(stroke_index) / stroke_frequency; 	
			uv = vec2(u, UV.y);			
			delta_u = stroke_spacing;
			adjacent_strokes = min(performance_max_adjacent_strokes, stroke_spacing > 1. ? 0 : int(floor(stroke_frequency)));		
		}
		else if(stroke_placement == 2) // Density
		{
			// What is density?
			// Number of strokes per unit length
			// For this one we need the total 
			// length of the stroke to get the count of 
			// stroke elements which can then be used to calculate spacing. 
			// Pack in UVs?						
			// We can do this one right now			
			stroke_index = accumulative_length * (stroke_density / 2.);
			float stroke_frequency = 1. / stroke_density;
			float u = fract(stroke_index) / abs(0.5*signed_offset) / stroke_density;
			uv = vec2(u, UV.y);
			delta_u = stroke_frequency / abs(signed_offset) * 2.;
			adjacent_strokes = min(performance_max_adjacent_strokes, delta_u > 1. ? 0 : int(floor(stroke_density)));
		}
		
		if(stroke_type != 1 || (accumulative_length / factor - accumulative_length) > abs(2.*signed_offset)) {
			int i = 0;
			float current_u = floor(stroke_index) + uv.x;
			vec4 current_sample = calculate_stroke(uv, stroke_index);		
			out_color = current_sample;
			// Stroke After
			i = 0;		
			while(i < adjacent_strokes) {
				++i;
				current_u += delta_u;
				float current_stroke_index = float(-i) + stroke_index;
				
				vec2 uv = vec2(fract(current_u), uv.y);
				current_sample = calculate_stroke(uv, current_u);
				out_color.rgb = mix(out_color.rgb, current_sample.rgb, (1. - out_color.a) * stroke_blend);				
				out_color.a = max(out_color.a, current_sample.a);
			}
			out_color.rgb =  randomize_color(out_color.rgb, uv);
		}
	}
	EMISSION *= out_color.rgb;
	ALPHA *= out_color.a;
}
