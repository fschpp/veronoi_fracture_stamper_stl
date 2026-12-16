class ErrorMalla(ValueError): pass      # la malla no se pudo cerrar o no es variedad
class ErrorHoja(ValueError): pass       # una pieza no entra en la hoja
class ErrorEntrada(ValueError): pass    # el modelo supera los topes de tamaño o cantidad (T11)
