export interface AppUserJson {
  id: string | number;
  name: string;
  email: string;
  role: string;
  created_at?: string;
}

export class AppUser {
  readonly id: string;
  readonly name: string;
  readonly email: string;
  readonly role: string;
  readonly createdAt?: string;

  constructor(params: {
    id: string;
    name: string;
    email: string;
    role: string;
    createdAt?: string;
  }) {
    this.id = params.id;
    this.name = params.name;
    this.email = params.email;
    this.role = params.role;
    this.createdAt = params.createdAt;
  }

  static fromJson(json: AppUserJson): AppUser {
    return new AppUser({
      id: String(json.id),
      name: String(json.name),
      email: String(json.email),
      role: String(json.role ?? "user"),
      createdAt: json.created_at,
    });
  }
}
