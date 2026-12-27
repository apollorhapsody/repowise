(class_declaration name: (identifier) @symbol.name) @symbol.def
(interface_declaration name: (identifier) @symbol.name) @symbol.def
(enum_declaration name: (identifier) @symbol.name) @symbol.def
(enum_abstract_declaration name: (identifier) @symbol.name) @symbol.def
(typedef_declaration name: (identifier) @symbol.name) @symbol.def
(abstract_declaration name: (identifier) @symbol.name) @symbol.def
(function_declaration name: (identifier) @symbol.name) @symbol.def
(enum_constructor name: (identifier) @symbol.name) @symbol.def
(function_declaration name: "new" @symbol.name) @symbol.def
(import_statement) @import.statement @import.module
(using_statement) @import.statement @import.module
(call_expression object: (identifier) @call.target) @call.site
(call_expression object: (member_expression object: (identifier) @call.receiver member: (identifier) @call.target)) @call.site
(call_expression object: (member_expression object: "this" @call.receiver member: (identifier) @call.target)) @call.site
(call_expression object: (member_expression object: (member_expression object: "this" member: (identifier) @call.receiver) member: (identifier) @call.target)) @call.site
(call_expression constructor: (type_name) @call.target) @call.site
