"""Контракт API в том виде, в каком его прислала команда (версия 1.0.0).

Лежит здесь строкой, а не отдельным JSON-файлом: тогда отсутствие контракта — ошибка импорта,
а не пропущенный тест. Новая версия контракта вставляется вместо текста целиком.
"""

# language=JSON
CONTRACT = """{
  "openapi": "3.0.3",
  "info": {
    "title": "Modelator API",
    "version": "1.0.0",
    "description": "Контракт React-клиента для MVP. Все запросы идут через /api на том же домене. Для приватных ответов Cache-Control: private, no-store. Не возвращать пароли, хеши или токены в JSON."
  },
  "servers": [
    {
      "url": "/"
    }
  ],
  "security": [
    {
      "session": []
    }
  ],
  "paths": {
    "/api/auth/register": {
      "post": {
        "operationId": "register",
        "summary": "Регистрация и вход",
        "description": "Проверить отдельное согласие, сохранить его текст, версию и серверное время UTC. Создать сессию.",
        "responses": {
          "200": {
            "description": "Успешно",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/Profile"
                }
              }
            },
            "headers": {
              "Set-Cookie": {
                "description": "HttpOnly, Path=/, SameSite=Strict, Secure при HTTPS. При выходе Max-Age=0.",
                "schema": {
                  "type": "string"
                }
              }
            }
          },
          "400": {
            "description": "Некорректные поля, пустой запрос или устаревшее согласие",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/Error"
                }
              }
            }
          },
          "403": {
            "description": "Недопустимый источник запроса",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/Error"
                }
              }
            }
          },
          "409": {
            "description": "Почта занята или отсутствует исходная модель для правки",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/Error"
                }
              }
            }
          },
          "413": {
            "description": "Тело запроса слишком большое",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/Error"
                }
              }
            }
          },
          "415": {
            "description": "Ожидается application/json",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/Error"
                }
              }
            }
          },
          "429": {
            "description": "Слишком много попыток. Повторите позже",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/Error"
                }
              }
            }
          },
          "500": {
            "description": "Ошибка сервера",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/Error"
                }
              }
            }
          }
        },
        "security": [],
        "requestBody": {
          "required": true,
          "content": {
            "application/json": {
              "schema": {
                "$ref": "#/components/schemas/Register"
              }
            }
          }
        }
      }
    },
    "/api/auth/login": {
      "post": {
        "operationId": "login",
        "summary": "Вход",
        "description": "Установить новую cookie сессии.",
        "responses": {
          "200": {
            "description": "Успешно",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/Profile"
                }
              }
            },
            "headers": {
              "Set-Cookie": {
                "description": "HttpOnly, Path=/, SameSite=Strict, Secure при HTTPS. При выходе Max-Age=0.",
                "schema": {
                  "type": "string"
                }
              }
            }
          },
          "400": {
            "description": "Некорректные поля, пустой запрос или устаревшее согласие",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/Error"
                }
              }
            }
          },
          "401": {
            "description": "Нет действующей сессии или неверные данные входа",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/Error"
                }
              }
            }
          },
          "403": {
            "description": "Недопустимый источник запроса",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/Error"
                }
              }
            }
          },
          "413": {
            "description": "Тело запроса слишком большое",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/Error"
                }
              }
            }
          },
          "415": {
            "description": "Ожидается application/json",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/Error"
                }
              }
            }
          },
          "429": {
            "description": "Слишком много попыток. Повторите позже",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/Error"
                }
              }
            }
          },
          "500": {
            "description": "Ошибка сервера",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/Error"
                }
              }
            }
          }
        },
        "security": [],
        "requestBody": {
          "required": true,
          "content": {
            "application/json": {
              "schema": {
                "$ref": "#/components/schemas/Login"
              }
            }
          }
        }
      }
    },
    "/api/auth/logout": {
      "post": {
        "operationId": "logout",
        "summary": "Выход",
        "description": "Фронт отправляет {}. Отозвать сессию и очистить cookie. Повторный выход допустим.",
        "responses": {
          "204": {
            "description": "Сессия закрыта",
            "headers": {
              "Set-Cookie": {
                "description": "HttpOnly, Path=/, SameSite=Strict, Secure при HTTPS. При выходе Max-Age=0.",
                "schema": {
                  "type": "string"
                }
              }
            }
          },
          "400": {
            "description": "Некорректные поля, пустой запрос или устаревшее согласие",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/Error"
                }
              }
            }
          },
          "403": {
            "description": "Недопустимый источник запроса",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/Error"
                }
              }
            }
          },
          "413": {
            "description": "Тело запроса слишком большое",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/Error"
                }
              }
            }
          },
          "415": {
            "description": "Ожидается application/json",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/Error"
                }
              }
            }
          },
          "500": {
            "description": "Ошибка сервера",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/Error"
                }
              }
            }
          }
        },
        "security": [],
        "requestBody": {
          "required": true,
          "content": {
            "application/json": {
              "schema": {
                "type": "object",
                "example": {}
              }
            }
          }
        }
      }
    },
    "/api/auth/me": {
      "get": {
        "operationId": "getMe",
        "summary": "Профиль",
        "description": "При загрузке страницы возвращать только имя и email.",
        "responses": {
          "200": {
            "description": "Успешно",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/Profile"
                }
              }
            }
          },
          "401": {
            "description": "Нет действующей сессии или неверные данные входа",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/Error"
                }
              }
            }
          },
          "500": {
            "description": "Ошибка сервера",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/Error"
                }
              }
            }
          }
        }
      }
    },
    "/api/process": {
      "post": {
        "operationId": "processModel",
        "summary": "Создание или правка",
        "description": "Синхронно. При edit=true фронт указывает modelId выбранной версии. Проверить владельца. Сохранить новый файл и сделать его текущим только после успеха. Исходник оставить доступным.",
        "responses": {
          "200": {
            "description": "Успешно",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/Result"
                }
              }
            }
          },
          "400": {
            "description": "Некорректные поля, пустой запрос или устаревшее согласие",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/Error"
                }
              }
            }
          },
          "401": {
            "description": "Нет действующей сессии или неверные данные входа",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/Error"
                }
              }
            }
          },
          "403": {
            "description": "Недопустимый источник запроса",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/Error"
                }
              }
            }
          },
          "409": {
            "description": "Почта занята или отсутствует исходная модель для правки",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/Error"
                }
              }
            }
          },
          "413": {
            "description": "Тело запроса слишком большое",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/Error"
                }
              }
            }
          },
          "415": {
            "description": "Ожидается application/json",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/Error"
                }
              }
            }
          },
          "422": {
            "description": "Генератор не смог выполнить запрос",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/Error"
                }
              }
            }
          },
          "500": {
            "description": "Ошибка сервера",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/Error"
                }
              }
            }
          }
        },
        "requestBody": {
          "required": true,
          "content": {
            "application/json": {
              "schema": {
                "$ref": "#/components/schemas/Generate"
              }
            }
          }
        }
      }
    },
    "/api/models": {
      "get": {
        "operationId": "listModels",
        "summary": "Мои модели",
        "description": "Все версии владельца от новых к старым. Пустая библиотека возвращает [].",
        "responses": {
          "200": {
            "description": "Успешно",
            "content": {
              "application/json": {
                "schema": {
                  "type": "array",
                  "items": {
                    "$ref": "#/components/schemas/Model"
                  }
                }
              }
            }
          },
          "401": {
            "description": "Нет действующей сессии или неверные данные входа",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/Error"
                }
              }
            }
          },
          "500": {
            "description": "Ошибка сервера",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/Error"
                }
              }
            }
          }
        }
      }
    },
    "/api/model/current": {
      "get": {
        "operationId": "currentModel",
        "summary": "Восстановление модели",
        "description": "Вернуть активную версию аккаунта или 204 без тела.",
        "responses": {
          "200": {
            "description": "Успешно",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/Result"
                }
              }
            }
          },
          "204": {
            "description": "Моделей пока нет"
          },
          "401": {
            "description": "Нет действующей сессии или неверные данные входа",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/Error"
                }
              }
            }
          },
          "500": {
            "description": "Ошибка сервера",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/Error"
                }
              }
            }
          }
        }
      },
      "post": {
        "operationId": "selectModel",
        "summary": "Открытие сохранённой версии",
        "description": "Назначить выбранную версию текущей без вызова ИИ и создания копии.",
        "responses": {
          "200": {
            "description": "Успешно",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/Result"
                }
              }
            }
          },
          "400": {
            "description": "Некорректные поля, пустой запрос или устаревшее согласие",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/Error"
                }
              }
            }
          },
          "401": {
            "description": "Нет действующей сессии или неверные данные входа",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/Error"
                }
              }
            }
          },
          "403": {
            "description": "Недопустимый источник запроса",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/Error"
                }
              }
            }
          },
          "404": {
            "description": "Объект не найден или недоступен",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/Error"
                }
              }
            }
          },
          "413": {
            "description": "Тело запроса слишком большое",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/Error"
                }
              }
            }
          },
          "415": {
            "description": "Ожидается application/json",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/Error"
                }
              }
            }
          },
          "500": {
            "description": "Ошибка сервера",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/Error"
                }
              }
            }
          }
        },
        "requestBody": {
          "required": true,
          "content": {
            "application/json": {
              "schema": {
                "$ref": "#/components/schemas/Select"
              }
            }
          }
        }
      }
    },
    "/api/files/{id}.3mf": {
      "get": {
        "operationId": "downloadModel",
        "summary": "Скачивание 3MF",
        "description": "Проверить владельца. Вернуть бинарный 3MF, миллиметры, Z вверх. Content-Disposition: attachment с именем файла. STL строится в браузере.",
        "responses": {
          "200": {
            "description": "Успешно",
            "content": {
              "model/3mf": {
                "schema": {
                  "type": "string",
                  "format": "binary"
                }
              }
            }
          },
          "401": {
            "description": "Нет действующей сессии или неверные данные входа",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/Error"
                }
              }
            }
          },
          "404": {
            "description": "Объект не найден или недоступен",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/Error"
                }
              }
            }
          },
          "500": {
            "description": "Ошибка сервера",
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/Error"
                }
              }
            }
          }
        },
        "parameters": [
          {
            "name": "id",
            "in": "path",
            "required": true,
            "schema": {
              "type": "string",
              "example": "m7",
              "minLength": 1
            },
            "description": "ID версии. Локальный сервер также поддерживает псевдоним current."
          }
        ]
      }
    }
  },
  "components": {
    "securitySchemes": {
      "session": {
        "type": "apiKey",
        "in": "cookie",
        "name": "modelator_sid"
      }
    },
    "schemas": {
      "Profile": {
        "type": "object",
        "properties": {
          "name": {
            "type": "string",
            "example": "Тимофей",
            "minLength": 1,
            "maxLength": 40
          },
          "email": {
            "type": "string",
            "example": "user@example.com",
            "format": "email",
            "maxLength": 254
          }
        },
        "required": [
          "name",
          "email"
        ]
      },
      "Register": {
        "type": "object",
        "properties": {
          "name": {
            "type": "string",
            "example": "Тимофей",
            "minLength": 1,
            "maxLength": 40
          },
          "email": {
            "type": "string",
            "example": "user@example.com",
            "format": "email",
            "maxLength": 254
          },
          "password": {
            "type": "string",
            "example": "Example-2026!",
            "format": "password",
            "writeOnly": true,
            "minLength": 8,
            "maxLength": 128
          },
          "consent": {
            "type": "boolean",
            "enum": [
              true
            ]
          },
          "consentVersion": {
            "type": "string",
            "example": "demo-2",
            "enum": [
              "demo-2"
            ]
          }
        },
        "required": [
          "name",
          "email",
          "password",
          "consent",
          "consentVersion"
        ]
      },
      "Login": {
        "type": "object",
        "properties": {
          "email": {
            "type": "string",
            "example": "user@example.com",
            "format": "email",
            "maxLength": 254
          },
          "password": {
            "type": "string",
            "example": "Example-2026!",
            "format": "password",
            "writeOnly": true,
            "minLength": 8,
            "maxLength": 128
          }
        },
        "required": [
          "email",
          "password"
        ]
      },
      "Model": {
        "type": "object",
        "properties": {
          "id": {
            "type": "string",
            "example": "m7",
            "minLength": 1
          },
          "title": {
            "type": "string",
            "example": "Маг с посохом"
          },
          "fileUrl": {
            "type": "string",
            "example": "/api/files/m7.3mf",
            "description": "Относительный URL на том же домене. Ссылка постоянна для этой версии."
          },
          "createdAt": {
            "type": "string",
            "example": "2026-12-17T11:00:00Z",
            "format": "date-time",
            "nullable": true,
            "description": "Для перенесённых старых файлов допустим null."
          },
          "parentId": {
            "type": "string",
            "example": "m6",
            "nullable": true,
            "description": "null при первоначальном создании."
          }
        },
        "required": [
          "id",
          "title",
          "fileUrl",
          "createdAt",
          "parentId"
        ]
      },
      "Result": {
        "type": "object",
        "properties": {
          "id": {
            "type": "string",
            "example": "m7",
            "minLength": 1
          },
          "title": {
            "type": "string",
            "example": "Маг с посохом"
          },
          "fileUrl": {
            "type": "string",
            "example": "/api/files/m7.3mf",
            "description": "Относительный URL на том же домене. Ссылка постоянна для этой версии."
          },
          "createdAt": {
            "type": "string",
            "example": "2026-12-17T11:00:00Z",
            "format": "date-time",
            "nullable": true,
            "description": "Для перенесённых старых файлов допустим null."
          },
          "parentId": {
            "type": "string",
            "example": "m6",
            "nullable": true,
            "description": "null при первоначальном создании."
          },
          "message": {
            "type": "string",
            "example": "Модель сохранена"
          }
        },
        "required": [
          "id",
          "title",
          "fileUrl",
          "createdAt",
          "parentId",
          "message"
        ]
      },
      "Generate": {
        "oneOf": [
          {
            "type": "object",
            "properties": {
              "prompt": {
                "type": "string",
                "example": "Маг с посохом",
                "minLength": 1,
                "maxLength": 500
              },
              "edit": {
                "type": "boolean",
                "enum": [
                  false
                ]
              }
            },
            "required": [
              "prompt",
              "edit"
            ]
          },
          {
            "type": "object",
            "properties": {
              "prompt": {
                "type": "string",
                "example": "Сделай посох короче",
                "minLength": 1,
                "maxLength": 500
              },
              "edit": {
                "type": "boolean",
                "enum": [
                  true
                ]
              },
              "modelId": {
                "type": "string",
                "example": "m7",
                "minLength": 1
              }
            },
            "required": [
              "prompt",
              "edit",
              "modelId"
            ]
          }
        ]
      },
      "Select": {
        "type": "object",
        "properties": {
          "id": {
            "type": "string",
            "example": "m7",
            "minLength": 1
          }
        },
        "required": [
          "id"
        ]
      },
      "Error": {
        "type": "object",
        "properties": {
          "message": {
            "type": "string",
            "example": "Войдите в аккаунт."
          },
          "code": {
            "type": "string",
            "example": "NO_SESSION"
          }
        },
        "required": [
          "message"
        ]
      }
    }
  }
}
"""
