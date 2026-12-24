Greasy File Format Specification
---

Version: v0.0.0 <br/>
Last Updated: 20 December 2026

> Note: The key words MUST, MUST NOT, REQUIRED, SHALL, SHALL NOT, SHOULD, SHOULD NOT, RECOMMENDED,  MAY, and OPTIONAL in this document are to be interpreted as described in RFC 2119.

# Part I: Front-Matter

## Introduction and Motivation
 
The Greasy file format is intended to act as an export format for both Blender's Grease Pencil and frame based mesh animations suitable for use in game engines. 

The creation of a new format is necessary because with the exception of Alembic, current available export formats are unsuitable for exporting frame based 3D animation with varying topology.

Alembic itself made design tradeoffs that make it less appealing for game engine usage for this use case: It typically produces quite large files and in our experience has a surfacing workflow that typically does not map particularly well to that of most game engines.

Another possible alternative to Alembic is using a technique known as Vertex Animation Textures (VATs). Quite simply put, this approch bakes vertex attributes into one or more lossless texture formats which are then read by specialized shaders which apply the vertex attributes to geometry. This is usually more storage efficient than Alembic and so is quite commonly used in VFX  workflows. However VATs also carry some undesireable traits: they are not suitable for varying topology and have size limits that correspond to the limits of the underlying texture. As an ad-hoc format, solutions of course could be found for these limitations, but ultimately it felt just as much work to design a binary format that is inherently suitable for frame based 3D animation.

The Greasy file format is the result of these efforts. 


## Design Considerations

## 1. Version Tolerance
The Greasy File Format aims to minimise breaking 
changes. Additions of new attributes and fields _SHOULD NOT_ introduce breaking changes to specification compliant exporters and importers.

A breaking change is defined as any change to the binary format that would prevent older versions of an  exporters from producing a specification compliant file and perhaps more importantly would prevent an importer from being able to parse a specification compliant file.

To denote when breaking changes, fixes, and additions occur, this specification follows [Semantic Versioning 2.0.0](https://semver.org/spec/v2.0.0.html).

However, beyond breaking changes, additions _MAY_ introduce visual changes to expected output that differ from that produced by older versions of specification compliant importers and exporters.

## 2. Reasonable File Sizes

The Greasy File Format aims to produce file sizes that are _reasonable_ for wide animation use in games. This is a soft design consideration and is dependant on the complexity of data and export settings.

To increase the specificity of this design consideration, it may suffice to state that 
the size of files produced by exporters _SHOULD_
be approximately within the same order of magnitude as vertex animation textures and an order of magnitude _less_ than an Alembic file containing similar data.

## 3. Grease Pencil Compatibility

The Greasy File Format _SHOULD_ aim to maintain parity with new grease pencil features when these become available in a Blender LTS version.

However, due consideration should be given to instances where Blender introduces breaking Grease Pencil changes. In these instances, the calculus _SHOULD_ veer towards compatibilty with earlier Greasy versions unless maintaining exporter compatibility becomes untenable. In such cases, a migration path _SHOULD_ be given to users, and attempts made to shield the API surface of libraries from these changes.

Importers _MAY_ choose to implement only a subset of grease pencil functionality. Feature Profiles may in future versions of this specification may be added to characterise importer support levels.

## 4. Support for memory streaming

For long animations with many elements, particularly on mobile or lower powered devices, animations may not fit comfortably in CPU or GPU memory. The Greasy File Format _MUST_ ensure that frame data can be streamed into memory rather than requiring that the entire file be stored in memory before it can be displayed.

## 5. Realtime Rendering
The Greasy File Format _MUST_ be designed to support real-time/interactive frame rates. This _MAY_ result in visual deviations from Blender's Grease Pencil implementation in the name of performance, though efforts _SHOULD_ be made to minimise the impact of such optimizations.

## 6. GPU friendly architecture

The Greasy File Format _MUST_ be designed in a way that is amenable to GPU rendering and computation. 

In particular, buffers _MUST_ be able to be uploaded to the GPU without requiring additional CPU transformations. This entails that GPU padding and alignment requirements are respected and that any vertex and index buffers can be directly used to populate draw calls.

Materials _MUST_ be sorted such that GPU batching is possible.

## 7. Performance Tuning
Both exporters and importers _SHOULD_ expose settings to allow for tuning of performance characteristics. The Greasy format _SHOULD_ be able to function on a wide array of devices, and thus it is necessary to finely control performance even at the cost of visual fidelity.

# Part II: Specification

## Binary Format


### Types

#### Integers
Integers _MAY_ either be 8, 16 or 32-bits in length and may be signed (`i8`, `i16`, `i32`) or unsigned (`u8`, `u16`, `u32`).

#### Floating Point Values
Floating point values _MAY_ either be 32-bits or 16-bits in length (`f16` or `f32`). Precision will be denoted prior to usage. Floating point values are encoded using the IEEE 754 specification. 

#### Offsets
Offsets _MAY_ either be 32-bits or 16-bits in length and are always encoded as an _unsigned integer_. The lack of signed values means that Greasy File Format only permits forward reference of values. Precision of offsets will be denoted prior to usage.

Offset values always represent the number of _bytes_ distance between a given and target position.

#### Indices
Offsets are _MAY_ either be 8, 16, or 32-bits in length and are always encoded as _unsigned integers_. Precision will be denoted prior to usage. Indices represent the element the zeroth-indexed position in an _array_.

####  Vectors
Vectors are made up of between 2,3 or 4 floating point values. A vector may be made up of either `f32` or `f16` values. Vector size and precision will be denoted prior to use.

#### Strings

All _varying_ strings are UTF-8 encoded and are preceeded by a 32-bit unsigned integer denoting the length of the string in bytes.

All _constant_ strings are UTF-8 encoded and are _NOT_ length delimited.

#### Homogenous Arrays

Homogenous arrays represent a sequence of values of a single type with fixed size. Homogenous arrays are preceeded by a _length_ and _stride_ encoded as two `u32` values representing the number of elements in the array, and the number of bytes between the start of values in the array respectively.

#### Heterogenous Arrays
Heterogenous arrays represent a sequence of values of a one or more types with variable size. 

Homogenous arrays are preceeded by a _length_ and encoded as a `u32` value representing the number of elements in the array. Each element in a heterogenous array is preceeded by a `u32` value indicating the number of bytes to the start of the next value in the array.

#### Polymorphic Fields
Polymorphic fields are used to represent items that can take on more than type of value. 

Data within a polymorphic field is preceeded by two `u32` values: the first representing the length of the value in bytes and the second representing the _type index_ of the value. The type index will be documented on a per field basis.

## Layout

```mermaid
---
config:
  theme: forest  
  treeView:
    markdownAlwaysOn: true
---
treeView-beta
greasy_file
    '"GREASY"'
    major_version
    header/
        gradients/
            count: u32
            values: list<Gradient>/
                size: offset
                value: Gradient/
                    base_color: color
                    type: u8
                    color_mode: u8
                    interpolation: u8
                    padding: u8
                    stops/                    
                        count: u32
                        values*/
                            size: offset
                            color: color
                            position: f32

        textures/
            count: u32
            values*/
                size: offset
                name: string
                texture_format: Enum<TEXTURE_FORMAT, u16>
        mesh_materials/
        stroke_materials/
        objects/            
        layers/            
        buffer_layouts/            
            strokes/
            stroke_positions/
            stroke_point_attributes/
            meshes/
            mesh_triangle_indices/
            mesh_vertex_positions/
            mesh_vertex_attributes/
    texture_data/        
    frames/
        frame_number
        layers/
            layer_index
            stroke_count
            stroke_point_count
            mesh_count
            mesh_triangle_count
            mesh_point_count
        buffers/            
            strokes
            stroke_positions
            stroke_point_attributes
            meshes
            mesh_triangle_indices
            mesh_vertex_positions
            mesh_vertex_attributes
```

### Magic String and Major Version
```mermaid
---
config:
  theme: forest  
  packet:
    showBits: true
    bitOrder: ascending
    bitsPerRow: 8
---
packet
0-5: "'GREASY'"
6-7: "Version"
```
The first 8 bytes of a Greasy File are made up of the UTF-8 magic constant string `GREASY` and then a `u16` value denoting the *major* greasy version of the file.
### Mesh Materials
```mermaid
---
config:
  theme: forest    
---
block
columns 3
  block:ID:3
    count
    block:Materials
        0
        1
        rest["..."]
    end
  end    
  block:MaterialDefn:3
    name
    fill_style
    fill_resource
  end
  block:FillDefn
    texture
  end
  0 --> MaterialDefn
  fill_resource --> FillDefn
```
### Stroke Materials
### Objects
#### Layers
### Textures
### Frames
#### Frame Header
#### Frame Buffer
#### Strokes
#### Meshes
### Vertex Buffers
### Index Buffers
### Stroke Point Attribute Buffers
### Mesh Vertex Atribute Buffers
