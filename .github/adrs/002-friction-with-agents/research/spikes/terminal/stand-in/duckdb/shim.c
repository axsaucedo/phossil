#define DUCKDB_EXTENSION_NAME agent_data
#include "duckdb_extension.h"
#include <string.h>
// What the extension uses of the duckdb crate, on DuckDB's own C interface. For trying things on a Mac without the crate.
DUCKDB_EXTENSION_GLOBAL
void *shim_open(duckdb_extension_info info, struct duckdb_extension_access *access) {
  duckdb_ext_api_v1 *res = (duckdb_ext_api_v1 *)access->get_api(info, "v1.2.0"); if (!res) return 0; duckdb_ext_api = *res;
  duckdb_connection c; if (duckdb_connect(*access->get_database(info), &c) == DuckDBError) return 0; return c; }
void *shim_type(int id) { return duckdb_create_logical_type((duckdb_type)id); }
void *shim_list_of(void *t) { return duckdb_create_list_type(t); }
void shim_free_type(void *t) { duckdb_logical_type x = t; duckdb_destroy_logical_type(&x); }
int shim_register(void *con, const char *name, void *extra, void (*bind)(duckdb_bind_info), void (*init)(duckdb_init_info), void (*func)(duckdb_function_info, duckdb_data_chunk), const char **names, void **types, int n) {
  duckdb_table_function f = duckdb_create_table_function(); duckdb_table_function_set_name(f, name); (void)extra;
  for (int i = 0; i < n; i++) duckdb_table_function_add_named_parameter(f, names[i], types[i]);
  duckdb_table_function_set_bind(f, bind); duckdb_table_function_set_init(f, init); duckdb_table_function_set_function(f, func);
  int ok = duckdb_register_table_function(con, f) == DuckDBSuccess;
  duckdb_logical_type v = duckdb_create_logical_type(DUCKDB_TYPE_VARCHAR); duckdb_table_function g = duckdb_create_table_function(); duckdb_table_function_set_name(g, name); duckdb_table_function_add_parameter(g, v);
  for (int i = 0; i < n; i++) duckdb_table_function_add_named_parameter(g, names[i], types[i]);
  duckdb_table_function_set_bind(g, bind); duckdb_table_function_set_init(g, init); duckdb_table_function_set_function(g, func); (void)g;
  duckdb_destroy_table_function(&f); duckdb_destroy_table_function(&g); duckdb_destroy_logical_type(&v); return ok; }
void shim_bind_column(void *b, const char *n, void *t) { duckdb_bind_add_result_column(b, n, t); }
void *shim_named(void *b, const char *n) { return duckdb_bind_get_named_parameter(b, n); }
unsigned long long shim_count(void *b) { return duckdb_bind_get_parameter_count(b); }
void *shim_param(void *b, unsigned long long i) { return duckdb_bind_get_parameter(b, i); }
char *shim_text(void *v) { return duckdb_get_varchar(v); }
void shim_free(void *p) { duckdb_free(p); }
void shim_free_value(void *p) { duckdb_value v = p; duckdb_destroy_value(&v); }
void shim_set_bind(void *b, void *d, void (*del)(void *)) { duckdb_bind_set_bind_data(b, d, del); }
void shim_bind_error(void *b, const char *e) { duckdb_bind_set_error(b, e); }
void shim_set_init(void *b, void *d, void (*del)(void *)) { duckdb_init_set_init_data(b, d, del); }
void shim_threads(void *b, unsigned long long n) { duckdb_init_set_max_threads(b, n); }
void *shim_get_bind(void *f) { return duckdb_function_get_bind_data(f); }
void *shim_get_init(void *f) { return duckdb_function_get_init_data(f); }
void *shim_vector(void *c, unsigned long long i) { return duckdb_data_chunk_get_vector(c, i); }
void shim_size(void *c, unsigned long long n) { duckdb_data_chunk_set_size(c, n); }
void shim_put(void *v, unsigned long long row, const char *s, unsigned long long n) { duckdb_vector_assign_string_element_len(v, row, s, n); }
void shim_null(void *v, unsigned long long row) { duckdb_vector_ensure_validity_writable(v); duckdb_validity_set_row_invalid(duckdb_vector_get_validity(v), row); }
void *shim_data(void *v) { return duckdb_vector_get_data(v); }
